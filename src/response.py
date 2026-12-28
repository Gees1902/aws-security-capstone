"""Event-driven lab response. Packaged into CloudFormation by build_template.py."""
import json
import logging
import os
import time
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

LOG = logging.getLogger()
LOG.setLevel(logging.INFO)
FLAGS = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
S3_EVENTS = {"PutBucketPublicAccessBlock", "DeleteBucketPublicAccessBlock", "DeletePublicAccessBlock"}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def emit(record):
    LOG.info(json.dumps(record, default=str))
    return record


def is_public_ssh(permissions):
    for rule in permissions:
        protocol = str(rule.get("IpProtocol"))
        exposes_ssh = protocol == "-1" or (
            protocol in ("tcp", "6")
            and rule.get("FromPort", 65536) <= 22 <= rule.get("ToPort", -1)
        )
        public = any(x.get("CidrIp") == "0.0.0.0/0" for x in rule.get("IpRanges", []))
        public |= any(x.get("CidrIpv6") == "::/0" for x in rule.get("Ipv6Ranges", []))
        if exposes_ssh and public:
            return True
    return False


def event_kind(event):
    if event.get("account") != os.environ["LAB_ACCOUNT"] or event.get("region") != os.environ["AWS_REGION"]:
        return None
    detail = event.get("detail", {})
    if event.get("source") == "aws.s3" and event.get("detail-type") == "AWS API Call via CloudTrail":
        bucket = (detail.get("requestParameters") or {}).get("bucketName")
        issuer = detail.get("userIdentity", {}).get("sessionContext", {}).get("sessionIssuer", {}).get("arn")
        if issuer == os.environ["RESPONSE_ROLE_ARN"]:
            return None
        if (detail.get("eventSource") == "s3.amazonaws.com"
                and detail.get("eventName") in S3_EVENTS
                and not detail.get("errorCode")
                and bucket == os.environ["TEST_BUCKET"]):
            return "s3"
    if event.get("source") == "aws.config" and event.get("detail-type") == "Config Rules Compliance Change":
        if (detail.get("configRuleName") == os.environ["CONFIG_RULE"]
                and detail.get("resourceId") == os.environ["SECURITY_GROUP"]
                and detail.get("resourceType") == "AWS::EC2::SecurityGroup"
                and detail.get("newEvaluationResult", {}).get("complianceType") == "NON_COMPLIANT"):
            return "network"
    return None


def maintenance_window(table, now, event):
    """Only a separate operator can write this reserved item; TTL is not authorization."""
    item = table.get_item(Key={"eventId": "CONTROL#S3"}, ConsistentRead=True).get("Item")
    if not item:
        return None
    try:
        issued, expiry = int(item["issuedAt"]), int(item["expiresAt"])
        valid = (item["mode"] == "MONITOR" and item["resource"] == os.environ["TEST_BUCKET"]
                 and bool(item["ticket"]) and bool(item["approvedBy"])
                 and item["changePrincipalArn"].startswith("arn:aws:iam::" + os.environ["LAB_ACCOUNT"] + ":")
                 and 0 < expiry - issued <= 900 and issued <= now + 5)
    except (KeyError, TypeError, ValueError):
        valid = False
    if not valid:
        raise ValueError("Invalid maintenance control; review operator configuration")
    if expiry <= now:
        return None
    identity = (event.get("detail") or {}).get("userIdentity") or {}
    actor = ((identity.get("sessionContext") or {}).get("sessionIssuer") or {}).get("arn") or identity.get("arn")
    if actor != item["changePrincipalArn"]:
        return None
    return {"ticket": item["ticket"], "approvedBy": item["approvedBy"], "changePrincipalArn": item["changePrincipalArn"], "expiresAt": expiry}


def restore_bucket(window=None):
    s3 = boto3.client("s3")
    args = {"Bucket": os.environ["TEST_BUCKET"], "ExpectedBucketOwner": os.environ["LAB_ACCOUNT"]}
    try:
        before = s3.get_public_access_block(**args)["PublicAccessBlockConfiguration"]
    except ClientError as error:
        if error.response["Error"]["Code"] != "NoSuchPublicAccessBlockConfiguration":
            raise
        before = {}
    if all(before.get(flag) is True for flag in FLAGS):
        return {"action": "NO_CHANGE", "resource": args["Bucket"], "before": before}
    if window:
        return {"action": "REVIEW_REQUIRED", "resource": args["Bucket"], "before": before,
                "maintenance": window, "reason": "Approved maintenance: automatic mutation paused"}
    s3.put_public_access_block(**args, PublicAccessBlockConfiguration=dict.fromkeys(FLAGS, True))
    after = s3.get_public_access_block(**args)["PublicAccessBlockConfiguration"]
    if not all(after.get(flag) is True for flag in FLAGS):
        raise RuntimeError("Bucket restrictions failed verification")
    return {"action": "RESTORED", "resource": args["Bucket"], "before": before, "after": after, "restored_at": utc_now()}


def check_network():
    group_id = os.environ["SECURITY_GROUP"]
    groups = boto3.client("ec2").describe_security_groups(GroupIds=[group_id])["SecurityGroups"]
    if not is_public_ssh(groups[0].get("IpPermissions", [])):
        return {"action": "NO_CHANGE", "resource": group_id, "reason": "Current rules restrict SSH"}
    return {"action": "NETWORK_ALERT", "resource": group_id,
            "reason": "Current rules permit public SSH. Follow the response runbook."}


def handler(event, context):
    kind = event_kind(event)
    if kind is None:
        return emit({"action": "IGNORED", "event_id": event.get("id"), "time": utc_now()})
    event_id = event.get("id")
    if not event_id:
        raise ValueError("EventBridge event id is required")
    table = boto3.resource("dynamodb").Table(os.environ["EVENT_TABLE"])
    now = int(time.time())
    saved = table.get_item(Key={"eventId": event_id}, ConsistentRead=True).get("Item", {})
    if saved.get("state") == "DONE":
        return emit({"action": "DUPLICATE", "event_id": event_id, "time": utc_now()})
    try:
        table.update_item(
            Key={"eventId": event_id},
            UpdateExpression="SET #s=:processing, leaseUntil=:lease, expiresAt=:expiry",
            ConditionExpression="attribute_not_exists(eventId) OR (#s <> :done AND leaseUntil < :now)",
            ExpressionAttributeNames={"#s": "state"},
            ExpressionAttributeValues={":processing": "PROCESSING", ":done": "DONE", ":lease": now + 90,
                                       ":expiry": now + 86400, ":now": now},
        )
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            latest = table.get_item(Key={"eventId": event_id}, ConsistentRead=True).get("Item", {})
            if latest.get("state") == "DONE":
                return emit({"action": "DUPLICATE", "event_id": event_id, "time": utc_now()})
        raise
    try:
        window = maintenance_window(table, now, event) if kind == "s3" else None
        # A saved result allows notification retries after a successful correction.
        if saved.get("payload"):
            result = json.loads(saved["payload"])
        else:
            observed_at = utc_now()
            result = restore_bucket(window) if kind == "s3" else check_network()
            result.update(event_id=event_id, event_time=event.get("time"), observed_at=observed_at,
                          actor=event.get("detail", {}).get("userIdentity", {}).get("arn"),
                          request_id=event.get("detail", {}).get("requestID"))
            table.update_item(Key={"eventId": event_id}, UpdateExpression="SET payload=:p",
                              ExpressionAttributeValues={":p": json.dumps(result)})
        if result["action"] != "NO_CHANGE":
            notification = boto3.client("sns").publish(
                TopicArn=os.environ["ALERT_TOPIC"], Subject="Capstone " + result["action"],
                Message=json.dumps(result, indent=2),
            )
            result["sns_message_id"] = notification["MessageId"]
            result["published_at"] = utc_now()
        table.update_item(Key={"eventId": event_id}, UpdateExpression="SET #s=:done, leaseUntil=:zero",
                          ExpressionAttributeNames={"#s": "state"},
                          ExpressionAttributeValues={":done": "DONE", ":zero": 0})
        return emit(result)
    except Exception as error:
        emit({"action": "FAILED", "event_id": event_id, "error": str(error), "time": utc_now()})
        table.update_item(Key={"eventId": event_id}, UpdateExpression="SET leaseUntil=:zero",
                          ExpressionAttributeValues={":zero": 0})
        # Raising makes Lambda retry. A CloudWatch Errors alarm also notifies SNS.
        raise
