"""Offline regression tests with fake AWS clients. No account or credentials required."""
import importlib.util
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch

# Fakes keep the offline suite usable before boto3 is installed.
class ClientError(Exception):
    def __init__(self, response, operation="test"):
        self.response = response
        super().__init__(str(response))


sys.modules.setdefault("boto3", types.ModuleType("boto3"))
sys.modules.setdefault("botocore", types.ModuleType("botocore"))
errors = types.ModuleType("botocore.exceptions")
errors.ClientError = ClientError
sys.modules["botocore.exceptions"] = errors
root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("response", root / "src/response.py")
response = importlib.util.module_from_spec(spec)
spec.loader.exec_module(response)


class MemoryTable:
    def __init__(self):
        self.items = {}

    def get_item(self, Key, **kwargs):
        return {"Item": dict(self.items.get(Key["eventId"], {}))}

    def update_item(self, Key, UpdateExpression, ExpressionAttributeValues, **kwargs):
        row = self.items.setdefault(Key["eventId"], {})
        v = ExpressionAttributeValues
        if "ConditionExpression" in kwargs and row.get("state") == "DONE":
            raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}})
        if ":processing" in v:
            row.update(state=v[":processing"], leaseUntil=v[":lease"], expiresAt=v[":expiry"])
        if ":p" in v:
            row["payload"] = v[":p"]
        if ":done" in v and ":processing" not in v:
            row["state"] = v[":done"]
        if ":zero" in v:
            row["leaseUntil"] = v[":zero"]


class ResponseTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"LAB_ACCOUNT": "123456789012", "AWS_REGION": "us-east-1",
            "TEST_BUCKET": "lab-test", "SECURITY_GROUP": "sg-test", "CONFIG_RULE": "lab-restricted-ssh",
            "RESPONSE_ROLE_ARN": "arn:aws:iam::123456789012:role/response", "EVENT_TABLE": "events",
            "ALERT_TOPIC": "arn:aws:sns:us-east-1:123456789012:alerts"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.s3, self.sns, self.ec2 = Mock(), Mock(), Mock()
        self.sns.publish.return_value = {"MessageId": "message-1"}
        self.table = MemoryTable()
        response.boto3.client = Mock(side_effect=lambda name: {"s3": self.s3, "sns": self.sns, "ec2": self.ec2}[name])
        response.boto3.resource = Mock(return_value=Mock(Table=Mock(return_value=self.table)))
        self.event = {"id": "event-1", "account": "123456789012", "region": "us-east-1", "time": "2026-12-03T00:00:00Z",
            "source": "aws.s3", "detail-type": "AWS API Call via CloudTrail", "detail": {
                "eventSource": "s3.amazonaws.com", "eventName": "PutBucketPublicAccessBlock",
                "requestParameters": {"bucketName": "lab-test"}}}
        self.good = dict.fromkeys(response.FLAGS, True)
        self.bad = {**self.good, "BlockPublicPolicy": False}

    def test_restores_and_notifies(self):
        self.s3.get_public_access_block.side_effect = [{"PublicAccessBlockConfiguration": self.bad},
                                                     {"PublicAccessBlockConfiguration": self.good}]
        result = response.handler(self.event, None)
        self.assertEqual(result["action"], "RESTORED")
        self.s3.put_public_access_block.assert_called_once()
        self.sns.publish.assert_called_once()

    def test_compliant_change_does_not_notify(self):
        self.s3.get_public_access_block.return_value = {"PublicAccessBlockConfiguration": self.good}
        self.assertEqual(response.handler(self.event, None)["action"], "NO_CHANGE")
        self.s3.put_public_access_block.assert_not_called()
        self.sns.publish.assert_not_called()

    def test_duplicate_event_does_not_repeat(self):
        self.s3.get_public_access_block.return_value = {"PublicAccessBlockConfiguration": self.good}
        response.handler(self.event, None)
        self.assertEqual(response.handler(self.event, None)["action"], "DUPLICATE")
        self.assertEqual(self.s3.get_public_access_block.call_count, 1)

    def test_notification_retry_uses_saved_result(self):
        self.s3.get_public_access_block.side_effect = [{"PublicAccessBlockConfiguration": self.bad},
                                                     {"PublicAccessBlockConfiguration": self.good}]
        self.sns.publish.side_effect = [RuntimeError("temporary failure"), {"MessageId": "retry"}]
        with self.assertRaises(RuntimeError):
            response.handler(self.event, None)
        self.assertEqual(response.handler(self.event, None)["sns_message_id"], "retry")
        self.s3.put_public_access_block.assert_called_once()

    def test_failed_restoration_raises(self):
        self.s3.get_public_access_block.return_value = {"PublicAccessBlockConfiguration": self.bad}
        self.s3.put_public_access_block.side_effect = RuntimeError("access denied")
        with self.assertRaises(RuntimeError):
            response.handler(self.event, None)
        self.sns.publish.assert_not_called()

    def test_ignores_other_bucket(self):
        self.event["detail"]["requestParameters"]["bucketName"] = "other"
        self.assertEqual(response.handler(self.event, None)["action"], "IGNORED")

    def test_ignores_own_remediation_and_failed_api_calls(self):
        self.event["detail"]["userIdentity"] = {"sessionContext": {"sessionIssuer": {"arn": os.environ["RESPONSE_ROLE_ARN"]}}}
        self.assertIsNone(response.event_kind(self.event))
        del self.event["detail"]["userIdentity"]
        self.event["detail"]["errorCode"] = "AccessDenied"
        self.assertIsNone(response.event_kind(self.event))

    def test_ignores_wrong_account_and_region(self):
        self.event["account"] = "999999999999"
        self.assertIsNone(response.event_kind(self.event))
        self.event["account"] = "123456789012"
        self.event["region"] = "eu-west-1"
        self.assertIsNone(response.event_kind(self.event))

    def test_public_ssh_protocol_and_range_boundaries(self):
        base = {"IpProtocol": "tcp", "FromPort": 20, "ToPort": 25, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}
        self.assertTrue(response.is_public_ssh([base]))
        self.assertFalse(response.is_public_ssh([{**base, "FromPort": 23}]))
        self.assertFalse(response.is_public_ssh([{**base, "IpProtocol": "udp"}]))
        self.assertTrue(response.is_public_ssh([{"IpProtocol": "-1", "Ipv6Ranges": [{"CidrIpv6": "::/0"}]}]))
        self.assertFalse(response.is_public_ssh([{**base, "IpRanges": [{"CidrIp": "192.0.2.0/24"}]}]))

    def test_stale_config_event_does_not_alert(self):
        self.ec2.describe_security_groups.return_value = {"SecurityGroups": [{"IpPermissions": []}]}
        event = {**self.event, "source": "aws.config", "detail-type": "Config Rules Compliance Change", "detail": {
            "configRuleName": "lab-restricted-ssh", "resourceId": "sg-test", "resourceType": "AWS::EC2::SecurityGroup",
            "newEvaluationResult": {"complianceType": "NON_COMPLIANT"}}}
        self.assertEqual(response.handler(event, None)["action"], "NO_CHANGE")
        self.sns.publish.assert_not_called()

    def test_network_alert(self):
        self.ec2.describe_security_groups.return_value = {"SecurityGroups": [{"IpPermissions": [{
            "IpProtocol": "tcp", "FromPort": 22, "ToPort": 22, "IpRanges": [{"CidrIp": "0.0.0.0/0"}]}]}]}
        event = {**self.event, "source": "aws.config", "detail-type": "Config Rules Compliance Change", "detail": {
            "configRuleName": "lab-restricted-ssh", "resourceId": "sg-test", "resourceType": "AWS::EC2::SecurityGroup",
            "newEvaluationResult": {"complianceType": "NON_COMPLIANT"}}}
        self.assertEqual(response.handler(event, None)["action"], "NETWORK_ALERT")
        self.sns.publish.assert_called_once()


if __name__ == "__main__":
    unittest.main()
