"""Deploy and exercise the capstone from VS Code on Windows, macOS, or Linux."""
import argparse
import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import boto3
from botocore.exceptions import ClientError, WaiterError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_template import build

FLAGS = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, default=str) + "\n", encoding="utf-8")


def output_values(session, stack):
    result = session.client("cloudformation").describe_stacks(StackName=stack)["Stacks"][0]
    if result["StackStatus"] not in ("CREATE_COMPLETE", "UPDATE_COMPLETE"):
        raise RuntimeError("Stack must be complete before testing: " + result["StackStatus"])
    return {x["OutputKey"]: x["OutputValue"] for x in result["Outputs"]}


def test_session(session, outputs):
    data = session.client("sts").assume_role(RoleArn=outputs["TestRoleArn"], RoleSessionName="CapstoneTest")["Credentials"]
    return boto3.Session(aws_access_key_id=data["AccessKeyId"], aws_secret_access_key=data["SecretAccessKey"],
                         aws_session_token=data["SessionToken"], region_name=session.region_name)


def preflight(session, reuse):
    identity = session.client("sts").get_caller_identity()
    config = session.client("config")
    recorders = config.describe_configuration_recorders()["ConfigurationRecorders"]
    channels = config.describe_delivery_channels()["DeliveryChannels"]
    statuses = config.describe_configuration_recorder_status()["ConfigurationRecordersStatus"]
    trails = session.client("cloudtrail").describe_trails(includeShadowTrails=True)["trailList"]
    report = {"time": timestamp(), "identity": identity, "region": session.region_name,
              "recorders": recorders, "recorder_status": statuses, "delivery_channels": channels, "trails": trails}
    print(json.dumps(report, indent=2, default=str))
    if not reuse and (recorders or channels):
        raise RuntimeError("Existing Config infrastructure found. Inspect it and use --reuse-config when it records security groups continuously.")
    if reuse:
        usable = False
        for rec in recorders:
            group = rec.get("recordingGroup", {})
            excluded = group.get("exclusionByResourceTypes", {}).get("resourceTypes", [])
            included = group.get("allSupported", False) or "AWS::EC2::SecurityGroup" in group.get("resourceTypes", [])
            strategy = group.get("recordingStrategy", {}).get("useOnly")
            if strategy == "EXCLUSION_BY_RESOURCE_TYPES":
                included = "AWS::EC2::SecurityGroup" not in excluded
            mode = rec.get("recordingMode", {})
            frequency = mode.get("recordingFrequency", "CONTINUOUS")
            for override in mode.get("recordingModeOverrides", []):
                if "AWS::EC2::SecurityGroup" in override.get("resourceTypes", []):
                    frequency = override["recordingFrequency"]
            running = any(s["name"] == rec["name"] and s.get("recording") for s in statuses)
            usable |= included and running and frequency == "CONTINUOUS"
        if not usable or not channels:
            raise RuntimeError("Reuse requires an active continuous security-group recorder and delivery channel. Existing settings were left in place.")
    return report


def deploy(args, session, folder):
    client = session.client("cloudformation")
    exists = False
    try:
        client.describe_stacks(StackName=args.stack)
        exists = True
    except ClientError as error:
        if error.response["Error"]["Code"] != "ValidationError" or "does not exist" not in str(error):
            raise
    # An existing stack is updated using the exact same Config ownership choice.
    if exists:
        old = client.describe_stacks(StackName=args.stack)["Stacks"][0]
        previous = {x["ParameterKey"]: x["ParameterValue"] for x in old.get("Parameters", [])}
        if previous.get("CreateConfigRecorder") != str(not args.reuse_config).lower():
            raise RuntimeError("Keep the original recorder ownership setting on updates.")
    pre = preflight(session, args.reuse_config or exists)
    write(folder / "preflight.json", pre)
    if not args.email or not args.test_principal_arn:
        raise ValueError("Deploy requires --email and --test-principal-arn (an IAM user or IAM role ARN).")
    account = pre["identity"]["Account"]
    if not args.test_principal_arn.startswith(f"arn:aws:iam::{account}:"):
        raise ValueError("The test principal must belong to the lab account.")
    template = build()
    write(ROOT / "infrastructure/template.json", template)
    body = json.dumps(template)
    client.validate_template(TemplateBody=body)
    parameters = [{"ParameterKey": k, "ParameterValue": v} for k, v in {
        "AlertEmail": args.email, "TestPrincipalArn": args.test_principal_arn,
        "CreateConfigRecorder": str(not args.reuse_config).lower()}.items()]
    request = {"StackName": args.stack, "TemplateBody": body, "Parameters": parameters,
               "Capabilities": ["CAPABILITY_IAM"], "Tags": [{"Key": "Project", "Value": "AWS-Security-Capstone"}]}
    operation = "update" if exists else "create"
    try:
        getattr(client, operation + "_stack")(**request)
        client.get_waiter("stack_" + operation + "_complete").wait(StackName=args.stack)
    except (ClientError, WaiterError) as error:
        if "No updates are to be performed" not in str(error):
            write(folder / "stack-events.json", client.describe_stack_events(StackName=args.stack))
            raise
    if not args.reuse_config:
        config = session.client("config")
        config.start_configuration_recorder(ConfigurationRecorderName=args.stack + "-recorder")
        write(folder / "recorder-status.json", config.describe_configuration_recorder_status())
    outputs = output_values(session, args.stack)
    write(folder / "stack-outputs.json", outputs)
    print(json.dumps(outputs, indent=2))
    print("Confirm the SNS subscription email before running tests.")


def group_state(test, outputs):
    return test.client("ec2").describe_security_groups(GroupIds=[outputs["SecurityGroup"]])["SecurityGroups"][0]


def wait_until(description, get_value, predicate, seconds=1200):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = get_value()
        if predicate(value):
            return value
        print("Waiting for " + description + "...")
        time.sleep(10)
    raise TimeoutError(description + " timed out. Capture the failure and investigate before repeating the test.")


def compliance(test, outputs):
    result = test.client("config").get_compliance_details_by_config_rule(ConfigRuleName=outputs["ConfigRule"])
    return [x for x in result.get("EvaluationResults", []) if
            x["EvaluationResultIdentifier"]["EvaluationResultQualifier"]["ResourceId"] == outputs["SecurityGroup"]]


def response_logs(test, outputs, start_ms):
    client = test.client("logs")
    records = []
    paginator = client.get_paginator("filter_log_events")
    for page in paginator.paginate(logGroupName=outputs["LogGroup"], startTime=start_ms):
        for event in page.get("events", []):
            message = event["message"]
            try:
                record = json.loads(message[message.index("{"):].strip())
                record["log_timestamp_ms"] = event["timestamp"]
                records.append(record)
            except (ValueError, json.JSONDecodeError):
                pass
    return records


def test_storage(test, outputs, folder):
    s3 = test.client("s3")
    bucket = outputs["TestBucket"]
    before = s3.get_public_access_block(Bucket=bucket)
    write(folder / "before.json", before)
    if not all(before["PublicAccessBlockConfiguration"].get(f) is True for f in FLAGS):
        raise RuntimeError("Restore the four bucket restrictions before this test.")
    if s3.list_objects_v2(Bucket=bucket, MaxKeys=1).get("KeyCount", 0):
        raise RuntimeError("The test bucket must be empty.")
    policy = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": "*",
              "Action": "s3:GetObject", "Resource": "arn:aws:s3:::" + bucket + "/*"}]}
    write(folder / "attempted-policy.json", policy)
    try:
        s3.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))
    except ClientError as error:
        write(folder / "policy-error.json", {"time": timestamp(), "response": error.response})
        message = error.response["Error"].get("Message", "").lower()
        attributable = "blockpublicaccess" in message or "blockpublicpolicy" in message or "block public" in message
        write(folder / "result.json", {"status": "REJECTED" if attributable else "REVIEW_REQUIRED",
              "block_public_access_attribution": attributable,
              "note": "Inspect IAM/SCP controls if the error does not explicitly identify Block Public Access."})
        if not attributable:
            raise RuntimeError("Policy rejected, but the error does not establish the cause. Review policy-error.json.")
    else:
        s3.delete_bucket_policy(Bucket=bucket)
        raise RuntimeError("Public policy was accepted and immediately removed. Investigate this failed test.")
    write(folder / "after.json", s3.get_public_access_block(Bucket=bucket))


def test_remediation(test, outputs, folder):
    s3 = test.client("s3")
    bucket = outputs["TestBucket"]
    baseline = s3.get_public_access_block(Bucket=bucket)
    write(folder / "before.json", baseline)
    if not all(baseline["PublicAccessBlockConfiguration"].get(f) is True for f in FLAGS):
        raise RuntimeError("Restore all four restrictions before remediation testing")
    if s3.list_objects_v2(Bucket=bucket, MaxKeys=1).get("KeyCount", 0):
        raise RuntimeError("The remediation test bucket must be empty.")
    # Change only BlockPublicPolicy. Other restrictions and account protections remain active.
    change = dict.fromkeys(FLAGS, True)
    change["BlockPublicPolicy"] = False
    started = int(time.time() * 1000)
    write(folder / "requested-change.json", {"time": timestamp(), "settings": change})
    try:
        request = s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=change)
        request_id = request["ResponseMetadata"]["RequestId"]
        write(folder / "change-response.json", request)
        write(folder / "immediate-state.json", s3.get_public_access_block(Bucket=bucket))
        after = wait_until("S3 restrictions restored", lambda: s3.get_public_access_block(Bucket=bucket),
                           lambda x: all(x["PublicAccessBlockConfiguration"].get(f) is True for f in FLAGS), 600)
        write(folder / "after.json", after)
        logs = wait_until("RESTORED notification publication", lambda: response_logs(test, outputs, started),
                          lambda rows: any(x.get("action") == "RESTORED" and x.get("sns_message_id")
                                           and x.get("request_id") == request_id for x in rows), 600)
        write(folder / "response-logs.json", logs)
        restored = next(x for x in logs if x.get("action") == "RESTORED" and x.get("request_id") == request_id)
        # A replay uses the real event id to exercise durable duplicate suppression.
        account = test.client("sts").get_caller_identity()["Account"]
        replay = {"id": restored["event_id"], "account": account, "region": test.region_name,
            "source": "aws.s3", "detail-type": "AWS API Call via CloudTrail", "time": restored.get("event_time"),
            "detail": {"eventSource": "s3.amazonaws.com", "eventName": "PutBucketPublicAccessBlock",
                       "requestParameters": {"bucketName": bucket}}}
        result = test.client("lambda").invoke(FunctionName=outputs["Function"], InvocationType="RequestResponse",
                                             Payload=json.dumps(replay).encode())
        replay_result = json.loads(result["Payload"].read())
        write(folder / "duplicate-replay.json", replay_result)
        if result.get("FunctionError") or replay_result.get("action") != "DUPLICATE":
            raise RuntimeError("Duplicate suppression test failed")
        write(folder / "result.json", {"automated_checks": "PASSED", "email_delivery": "MANUAL_VERIFICATION_REQUIRED",
              "elapsed_observed_seconds": round((time.time() * 1000 - started) / 1000, 1),
              "event_id": restored["event_id"], "sns_message_id": restored["sns_message_id"],
              "metrics": {
                  "storage_restore_seconds": (datetime.fromisoformat(restored["restored_at"]) - datetime.fromtimestamp(started / 1000, timezone.utc)).total_seconds(),
                  "sns_acceptance_seconds": (datetime.fromisoformat(restored["published_at"]) - datetime.fromisoformat(restored["observed_at"])).total_seconds()
              }})
    finally:
        s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=dict.fromkeys(FLAGS, True))


def test_network(test, outputs, folder):
    ec2 = test.client("ec2")
    sg = outputs["SecurityGroup"]
    interfaces = ec2.describe_network_interfaces(Filters=[{"Name": "group-id", "Values": [sg]}])["NetworkInterfaces"]
    if interfaces or group_state(test, outputs).get("IpPermissions"):
        raise RuntimeError("Test requires the designated unattached group with no inbound rules.")
    write(folder / "before.json", group_state(test, outputs))
    wait_until("initial COMPLIANT evaluation", lambda: compliance(test, outputs),
               lambda x: bool(x) and x[0]["ComplianceType"] == "COMPLIANT")
    started = datetime.now(timezone.utc)
    permission = [{"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22,
                   "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "Capstone controlled test"}]}]
    added = False
    try:
        ec2.authorize_security_group_ingress(GroupId=sg, IpPermissions=permission)
        added = True
        write(folder / "prohibited-state.json", group_state(test, outputs))
        noncompliant = wait_until("fresh NON_COMPLIANT result", lambda: compliance(test, outputs),
            lambda x: bool(x) and x[0]["ComplianceType"] == "NON_COMPLIANT"
            and x[0]["EvaluationResultIdentifier"]["OrderingTimestamp"] >= started)
        detected_at = datetime.now(timezone.utc)
        write(folder / "noncompliant.json", noncompliant)
        logs = wait_until("NETWORK_ALERT publication", lambda: response_logs(test, outputs, int(started.timestamp()*1000)),
                          lambda rows: any(x.get("action") == "NETWORK_ALERT" and x.get("sns_message_id") for x in rows), 600)
        write(folder / "response-logs.json", logs)
    finally:
        if added:
            removed_at = datetime.now(timezone.utc)
            ec2.revoke_security_group_ingress(GroupId=sg, IpPermissions=permission)
            write(folder / "after.json", group_state(test, outputs))
    compliant = wait_until("return to COMPLIANT", lambda: compliance(test, outputs),
        lambda x: bool(x) and x[0]["ComplianceType"] == "COMPLIANT"
        and x[0]["EvaluationResultIdentifier"]["OrderingTimestamp"] >= started)
    write(folder / "compliant.json", compliant)
    alert = next(x for x in logs if x.get("action") == "NETWORK_ALERT" and x.get("sns_message_id"))
    write(folder / "result.json", {"automated_checks": "PASSED", "email_delivery": "MANUAL_VERIFICATION_REQUIRED",
          "event_id": alert["event_id"], "sns_message_id": alert["sns_message_id"],
          "metrics": {
              "network_detection_seconds": (detected_at - started).total_seconds(),
              "network_recovery_seconds": (datetime.now(timezone.utc) - removed_at).total_seconds(),
              "sns_acceptance_seconds": (datetime.fromisoformat(alert["published_at"]) - datetime.fromisoformat(alert["observed_at"])).total_seconds()
          }})


def test_permitted(test, outputs, folder):
    started = int(time.time() * 1000)
    bucket = outputs["TestBucket"]
    request = test.client("s3").put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=dict.fromkeys(FLAGS, True))
    request_id = request["ResponseMetadata"]["RequestId"]
    write(folder / "change-response.json", request)
    logs = wait_until("compliant settings processed", lambda: response_logs(test, outputs, started),
                     lambda rows: any(x.get("action") == "NO_CHANGE" and x.get("request_id") == request_id for x in rows), 600)
    write(folder / "logs.json", logs)
    if any(x.get("action") == "RESTORED" and x.get("resource") == bucket for x in logs):
        raise RuntimeError("Unexpected correction during permitted-change test. Check concurrent test activity.")
    write(folder / "result.json", {"automated_checks": "PASSED", "notification_absence": "VERIFY_IN_INBOX",
          "note": "Finite observation cannot establish the absence of all delayed notifications."})


def collect(test, outputs, folder):
    write(folder / "bucket-settings.json", test.client("s3").get_public_access_block(Bucket=outputs["TestBucket"]))
    write(folder / "security-group.json", group_state(test, outputs))
    write(folder / "compliance.json", compliance(test, outputs))
    write(folder / "subscriptions.json", test.client("sns").list_subscriptions_by_topic(TopicArn=outputs["AlertTopic"]))
    start = datetime.now(timezone.utc).timestamp() - 86400
    relevant = []
    for page in test.client("cloudtrail").get_paginator("lookup_events").paginate(
            StartTime=datetime.fromtimestamp(start, timezone.utc), LookupAttributes=[{
                "AttributeKey": "EventSource", "AttributeValue": "ec2.amazonaws.com"}]):
        for row in page["Events"]:
            event = json.loads(row["CloudTrailEvent"])
            if (event.get("requestParameters") or {}).get("groupId") == outputs["SecurityGroup"]:
                relevant.append(event)
    write(folder / "cloudtrail-network.json", relevant)
    bucket_events = []
    for page in test.client("cloudtrail").get_paginator("lookup_events").paginate(
            StartTime=datetime.fromtimestamp(start, timezone.utc), LookupAttributes=[{
                "AttributeKey": "EventSource", "AttributeValue": "s3.amazonaws.com"}]):
        for row in page["Events"]:
            event = json.loads(row["CloudTrailEvent"])
            if (event.get("requestParameters") or {}).get("bucketName") == outputs["TestBucket"]:
                bucket_events.append(event)
    write(folder / "cloudtrail-storage.json", bucket_events)
    write(folder / "response-logs.json", response_logs(test, outputs, int(start * 1000)))
    print("CloudTrail can arrive later. Repeat collect if relevant records have not arrived yet.")


def cleanup(args, session, folder):
    outputs = output_values(session, args.stack)
    write(folder / "outputs-before-cleanup.json", outputs)
    cf = session.client("cloudformation")
    cf.delete_stack(StackName=args.stack)
    cf.get_waiter("stack_delete_complete").wait(StackName=args.stack)
    result = {"stack_deleted": True, "retained_audit_bucket": outputs["AuditBucket"], "time": timestamp()}
    if args.purge_audit_data:
        # Trail and lab-owned recorder have been deleted before audit data is removed.
        bucket = session.resource("s3").Bucket(outputs["AuditBucket"])
        for response in bucket.objects.all().delete():
            if response.get("Errors"):
                raise RuntimeError("Audit object deletion failed: " + json.dumps(response["Errors"]))
        bucket.delete()
        result["retained_audit_bucket"] = None
    write(folder / "cleanup.json", result)
    print(json.dumps(result, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["preflight", "deploy", "test-storage", "test-remediation", "test-network",
                                            "test-permitted", "test-iam", "collect", "cleanup"])
    parser.add_argument("--profile", default=None)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--stack", default="capstone-security")
    parser.add_argument("--email")
    parser.add_argument("--test-principal-arn")
    parser.add_argument("--reuse-config", action="store_true")
    parser.add_argument("--purge-audit-data", action="store_true", help="Also permanently delete the retained audit bucket and its records")
    args = parser.parse_args()
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    folder = ROOT / "evidence" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + args.command + "-" + uuid.uuid4().hex[:6])
    folder.mkdir(parents=True)
    write(folder / "run.json", {"command": args.command, "stack": args.stack, "region": args.region, "started": timestamp()})
    try:
        if args.command == "preflight":
            write(folder / "preflight.json", preflight(session, args.reuse_config))
        elif args.command == "deploy":
            deploy(args, session, folder)
        elif args.command == "cleanup":
            cleanup(args, session, folder)
        else:
            outputs = output_values(session, args.stack)
            test = test_session(session, outputs)
            if args.command.startswith("test-"):
                subscriptions = test.client("sns").list_subscriptions_by_topic(TopicArn=outputs["AlertTopic"])["Subscriptions"]
                if not any(x["Protocol"] == "email" and x["SubscriptionArn"] != "PendingConfirmation" for x in subscriptions):
                    raise RuntimeError("Confirm the SNS email subscription before running the tests.")
            if args.command == "test-iam":
                try:
                    test.client("s3").get_public_access_block(Bucket=outputs["AuditBucket"])
                except ClientError as error:
                    write(folder / "denied-audit-access.json", error.response)
                    if error.response["Error"]["Code"] != "AccessDenied":
                        raise

                else:
                    raise RuntimeError("Test role unexpectedly accessed audit bucket settings")
                try:
                    test.client("dynamodb").get_item(TableName=outputs["EventTable"], Key={"eventId": {"S": "CONTROL#S3"}})
                except ClientError as error:
                    write(folder / "denied-control-access.json", error.response)
                    if error.response["Error"]["Code"] not in ("AccessDeniedException", "AccessDenied"):
                        raise
                else:
                    raise RuntimeError("Test role unexpectedly read operator control")
                write(folder / "result.json", {"automated_checks": "PASSED", "expected_denial": True,
                      "control_read_denied": True})
            else:
                actions = {"test-storage": test_storage, "test-remediation": test_remediation,
                           "test-network": test_network, "test-permitted": test_permitted, "collect": collect}
                actions[args.command](test, outputs, folder)
        write(folder / "execution.json", {"script_completed": True, "finished": timestamp(),
                                         "note": "Email receipt and screenshots require human verification."})
    except Exception as error:
        write(folder / "execution.json", {"script_completed": False, "error": str(error), "finished": timestamp()})
        raise
    finally:
        print("Evidence folder: " + str(folder))


if __name__ == "__main__":
    main()
