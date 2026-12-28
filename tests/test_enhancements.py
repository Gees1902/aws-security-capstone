"""Meaningful offline checks for acceptance, operator recovery, and generated permissions."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock

sys.modules.setdefault("boto3", types.ModuleType("boto3"))
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import acceptance
import operator_controls as control
from build_template import build


class OperatorTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.s3, self.ec2, self.sts = Mock(), Mock(), Mock()
        self.session.client.side_effect = lambda name: {"s3": self.s3, "ec2": self.ec2, "sts": self.sts}[name]
        self.sts.get_caller_identity.return_value = {"Account": "123456789012", "Arn": "operator"}
        self.s3.list_objects_v2.return_value = {"KeyCount": 0}
        self.s3.get_public_access_block.return_value = {"PublicAccessBlockConfiguration": dict.fromkeys(control.FLAGS, True)}
        self.out = {"EventTable": "events", "TestBucket": "lab-test", "SecurityGroup": "sg-test", "TestRoleArn": "arn:aws:iam::123456789012:role/test"}
        self.table = self.session.resource.return_value.Table.return_value
        self.ec2.describe_network_interfaces.return_value = {"NetworkInterfaces": []}
        self.ec2.describe_security_groups.return_value = {"SecurityGroups": [{"IpPermissions": []}]}

    def test_maintenance_records_approval_and_short_expiry(self):
        result = control.execute("maintenance-start", self.session, self.out, "CHG-1", 5)
        record = result["control"]
        self.assertEqual(record["expiresAt"] - record["issuedAt"], 300)
        self.assertEqual(record["approvedBy"], "operator")
        self.table.put_item.assert_called_once()
        self.s3.put_public_access_block.assert_not_called()

    def test_invalid_window_does_not_write(self):
        with self.assertRaises(ValueError):
            control.execute("maintenance-start", self.session, self.out, "CHG-1", 16)
        self.table.put_item.assert_not_called()

    def test_nonempty_bucket_blocks_recovery_before_mutation(self):
        self.s3.list_objects_v2.return_value = {"KeyCount": 1}
        with self.assertRaises(RuntimeError):
            control.execute("recover", self.session, self.out)
        self.s3.put_public_access_block.assert_not_called()
        self.ec2.revoke_security_group_ingress.assert_not_called()
        self.table.delete_item.assert_not_called()

    def test_end_restores_then_clears_control(self):
        control.execute("maintenance-end", self.session, self.out)
        self.s3.put_public_access_block.assert_called_once()
        self.table.delete_item.assert_called_once_with(Key={"eventId": control.CONTROL})

    def test_failed_verification_retains_control(self):
        self.s3.get_public_access_block.return_value = {"PublicAccessBlockConfiguration": {}}
        with self.assertRaises(RuntimeError):
            control.execute("maintenance-end", self.session, self.out)
        self.table.delete_item.assert_not_called()

    def test_attached_group_blocks_recovery(self):
        self.ec2.describe_network_interfaces.return_value = {"NetworkInterfaces": [{"NetworkInterfaceId": "eni-test"}]}
        with self.assertRaises(RuntimeError):
            control.execute("recover", self.session, self.out)
        self.ec2.revoke_security_group_ingress.assert_not_called()
        self.s3.put_public_access_block.assert_not_called()

    def test_recovery_preserves_unrelated_public_rule(self):
        self.ec2.describe_security_groups.return_value = {"SecurityGroups": [{"IpPermissions": [{
            "IpProtocol": "tcp", "FromPort": 22, "ToPort": 22,
            "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "Other owner"}]}]}]}
        result = control.execute("recover", self.session, self.out)
        self.assertTrue(result["public_ssh_remaining"])
        self.assertIn("REVIEW_REQUIRED", result["status"])
        self.ec2.revoke_security_group_ingress.assert_not_called()

    def test_recovery_removes_only_named_test_rule(self):
        rule = {"IpProtocol": "tcp", "FromPort": 22, "ToPort": 22,
                "IpRanges": [{"CidrIp": "0.0.0.0/0", "Description": "Capstone controlled test"}]}
        self.ec2.describe_security_groups.side_effect = [{"SecurityGroups": [{"IpPermissions": [rule]}]},
                                                       {"SecurityGroups": [{"IpPermissions": []}]}]
        result = control.execute("recover", self.session, self.out)
        self.assertFalse(result["public_ssh_remaining"])
        self.ec2.revoke_security_group_ingress.assert_called_once()


class AcceptanceTests(unittest.TestCase):
    def run_folder(self, root, name, command, metrics=None, passed=True):
        folder = Path(root) / name
        folder.mkdir()
        for file, data in {"run.json": {"command": command}, "execution.json": {"script_completed": passed},
                           "result.json": {"automated_checks": "PASSED" if passed else "FAILED", "metrics": metrics or {}, "expected_denial": True, "control_read_denied": True}}.items():
            (folder / file).write_text(json.dumps(data))
        return folder

    def test_receipts_must_be_an_array(self):
        with self.assertRaises(ValueError):
            acceptance.evaluate([], {"event_id": "incorrect shape"})

    def test_no_evidence_is_pending(self):
        result = acceptance.evaluate([], [])
        self.assertEqual(result["status"], "PENDING")
        self.assertIsNone(result["functional_success_percent"])

    def test_failure_cannot_be_hidden_by_missing_samples(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.run_folder(root, "fail", "test-remediation", passed=False)
            result = acceptance.evaluate([folder], [])
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["remediation_success_percent"], 0)

    def test_slow_restore_fails_acceptance(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.run_folder(root, "slow", "test-remediation", {"storage_restore_seconds": 601, "sns_acceptance_seconds": 10})
            self.assertEqual(acceptance.evaluate([folder], [])["status"], "FAIL")

    def test_old_result_cannot_pass_new_timing_targets(self):
        with tempfile.TemporaryDirectory() as root:
            folder = self.run_folder(root, "old", "test-remediation")
            result = acceptance.evaluate([folder], [])
            self.assertEqual(result["status"], "PENDING")
            self.assertTrue(any("missing/invalid" in x for x in result["pending"]))

    def test_complete_batch_requires_correlated_inbox_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            folders, receipts = [], []
            for command, count in acceptance.REQUIRED.items():
                for number in range(count):
                    event_id = command + str(number)
                    folder = self.run_folder(root, event_id, command, dict.fromkeys(acceptance.LIMITS, 10))
                    if command in ("test-remediation", "test-network"):
                        result = json.loads((folder / "result.json").read_text())
                        result.update(event_id=event_id, sns_message_id="sns-" + event_id)
                        (folder / "result.json").write_text(json.dumps(result))
                        (folder / "response-logs.json").write_text(json.dumps([{**result, "published_at": "2026-12-27T00:00:00+00:00"}]))
                        receipts.append({"event_id": event_id, "sns_message_id": "sns-" + event_id,
                                         "received_at": "2026-12-27T00:01:00+00:00", "evidence_file": "private/inbox.png"})
                    folders.append(folder)
            self.assertEqual(acceptance.evaluate(folders, [])["status"], "PENDING")
            self.assertEqual(acceptance.evaluate(folders, receipts)["status"], "PASS")


class TemplateTests(unittest.TestCase):
    def test_response_cannot_update_operator_control(self):
        resources = build()["Resources"]
        statements = resources["ResponseRole"]["Properties"]["Policies"][0]["PolicyDocument"]["Statement"]
        update = next(x for x in statements if x["Action"] == "dynamodb:UpdateItem")
        self.assertEqual(update["Condition"]["ForAllValues:StringNotEquals"]["dynamodb:LeadingKeys"], [control.CONTROL])
        self.assertFalse(any(x["Action"] in ("dynamodb:PutItem", "dynamodb:DeleteItem") for x in statements))
        self.assertFalse(resources["Recorder"]["Properties"]["StartedOnCreate"])

    def test_budget_is_account_wide_and_notifications_only(self):
        template = json.loads((ROOT / "infrastructure/budget.json").read_text())
        resource = template["Resources"]["SpendingBudget"]
        self.assertNotIn("CostFilters", resource["Properties"]["Budget"])
        notifications = resource["Properties"]["NotificationsWithSubscribers"]
        self.assertEqual(len(notifications), 3)
        self.assertTrue(all(x["Subscribers"][0]["SubscriptionType"] == "EMAIL" for x in notifications))
