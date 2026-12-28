"""Operator-only maintenance control and safe lab recovery. Never use the test role."""
import argparse
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import boto3

FLAGS = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
CONTROL = "CONTROL#S3"
ROOT = Path(__file__).resolve().parents[1]


def resources(session, stack):
    data = session.client("cloudformation").describe_stacks(StackName=stack)["Stacks"][0]
    if data["StackStatus"] not in ("CREATE_COMPLETE", "UPDATE_COMPLETE"):
        raise RuntimeError("Recover only a completed lab stack; investigate other stack states first")
    return {x["OutputKey"]: x["OutputValue"] for x in data["Outputs"]}


def bucket_args(session, outputs):
    account = session.client("sts").get_caller_identity()["Account"]
    return {"Bucket": outputs["TestBucket"], "ExpectedBucketOwner": account}


def require_empty(s3, args):
    if s3.list_objects_v2(**args, MaxKeys=1).get("KeyCount", 0):
        raise RuntimeError("This recovery tool requires an empty designated lab bucket")


def restore_bucket(s3, args):
    require_empty(s3, args)
    s3.put_public_access_block(**args, PublicAccessBlockConfiguration=dict.fromkeys(FLAGS, True))
    state = s3.get_public_access_block(**args)["PublicAccessBlockConfiguration"]
    if not all(state.get(k) is True for k in FLAGS):
        raise RuntimeError("Restoration verification failed; maintenance control retained for investigation")
    return state


def execute(command, session, outputs, ticket=None, minutes=5, change_principal=None):
    table = session.resource("dynamodb").Table(outputs["EventTable"])
    if command == "status":
        return {"control": table.get_item(Key={"eventId": CONTROL}, ConsistentRead=True).get("Item"),
                "now": int(time.time())}
    s3 = session.client("s3")
    args = bucket_args(session, outputs)
    if command == "maintenance-start":
        if not ticket or not 1 <= minutes <= 15:
            raise ValueError("Provide an approval reference and a duration of 1–15 minutes")
        require_empty(s3, args)
        state = s3.get_public_access_block(**args)["PublicAccessBlockConfiguration"]
        if not all(state.get(k) is True for k in FLAGS):
            raise RuntimeError("Start maintenance only from a verified secure baseline")
        identity = session.client("sts").get_caller_identity()
        change_principal = change_principal or outputs["TestRoleArn"]
        if not re.fullmatch(r"arn:aws:iam::" + identity["Account"] + r":(?:role|user)/.+", change_principal):
            raise ValueError("Approved changer must be an exact IAM user or role ARN in this lab account")
        now = int(time.time())
        item = {"eventId": CONTROL, "mode": "MONITOR", "resource": outputs["TestBucket"],
                "issuedAt": now, "expiresAt": now + minutes * 60, "ticket": ticket,
                "approvedBy": identity["Arn"], "changePrincipalArn": change_principal}
        table.put_item(Item=item, ConditionExpression="attribute_not_exists(eventId) OR expiresAt <= :now",
                       ExpressionAttributeValues={":now": now})
        return {"action": "MAINTENANCE_STARTED", "control": item}
    if command not in ("maintenance-end", "recover"):
        raise ValueError("Unknown operator command")
    require_empty(s3, args)
    ec2 = session.client("ec2")
    removed = []
    if command == "recover":
        sg = outputs["SecurityGroup"]
        if ec2.describe_network_interfaces(Filters=[{"Name": "group-id", "Values": [sg]}])["NetworkInterfaces"]:
            raise RuntimeError("Designated test group is attached; stop and investigate before recovery")
        # Remove only the precise test rule created by lab.py. Preserve unrelated rules.
        group = ec2.describe_security_groups(GroupIds=[sg])["SecurityGroups"][0]
        for rule in group.get("IpPermissions", []):
            if str(rule.get("IpProtocol")) in ("tcp", "6") and rule.get("FromPort") == 22 and rule.get("ToPort") == 22:
                for cidr in rule.get("IpRanges", []):
                    if cidr.get("CidrIp") == "0.0.0.0/0" and cidr.get("Description") == "Capstone controlled test":
                        permission = {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22,
                                      "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}
                        ec2.revoke_security_group_ingress(GroupId=sg, IpPermissions=[permission])
                        removed.append(permission)
    state = restore_bucket(s3, args)
    table.delete_item(Key={"eventId": CONTROL})
    result = {"action": "SECURE_BASELINE_RESTORED", "bucket_flags": state, "removed_test_rules": removed}
    if command == "recover":
        from response_check import public_ssh
        group = ec2.describe_security_groups(GroupIds=[outputs["SecurityGroup"]])["SecurityGroups"][0]
        result["public_ssh_remaining"] = public_ssh(group.get("IpPermissions", []))
        if result["public_ssh_remaining"]:
            result["status"] = "REVIEW_REQUIRED: unrelated public SSH rule preserved"
        else:
            result["status"] = "BASELINE_VERIFIED; await fresh Config COMPLIANT evaluation"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["status", "maintenance-start", "maintenance-end", "recover"])
    parser.add_argument("--profile", default="gloria")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--stack", default="capstone-security")
    parser.add_argument("--ticket")
    parser.add_argument("--minutes", type=int, default=5)
    parser.add_argument("--change-principal-arn", help="Exact approved IAM user/role ARN; defaults to the stack test role")
    args = parser.parse_args()
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    folder = ROOT / "evidence" / (stamp + "-operator-" + args.command)
    folder.mkdir(parents=True)
    try:
        result = execute(args.command, session, resources(session, args.stack), args.ticket, args.minutes, args.change_principal_arn)
    except Exception as error:
        (folder / "result.json").write_text(json.dumps({"status": "FAILED", "error": str(error)}, indent=2))
        raise
    (folder / "result.json").write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps(result, indent=2, default=str))
    print("Evidence:", folder)


if __name__ == "__main__":
    main()
