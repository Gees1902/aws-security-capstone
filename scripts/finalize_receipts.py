"""Record the six user-confirmed inbox observations and evaluate the fixed acceptance batch.
No AWS calls. Uses the existing local result files and original email references.
"""
import json
from pathlib import Path
import shutil
from datetime import datetime, timezone
from acceptance import evaluate

ROOT = Path(__file__).resolve().parents[1]
OBSERVATIONS = [
    ("20261228T034437Z-test-remediation-9e9918", "fb06a288", "2026-12-27T21:48:00-06:00"),
    ("20261228T040035Z-test-network-acacbe", "c31f44b0", "2026-12-27T22:03:00-06:00"),
    ("20261228T051436Z-test-remediation-cace6c", "07d40db7", "2026-12-27T23:14:00-06:00"),
    ("20261228T051830Z-test-remediation-32d52a", "34d72d77", "2026-12-27T23:18:00-06:00"),
    ("20261228T052933Z-test-network-5ed615", "9520cb3a", "2026-12-27T23:31:00-06:00"),
    ("20261228T053948Z-test-network-e3b445", "1cac49d0", "2026-12-27T23:42:00-06:00"),
]
BASE_RUNS = ["20261228T033716Z-test-iam-cd864d", "20261228T034109Z-test-storage-45900f",
             "20261228T035138Z-test-permitted-f841f6"]


def main():
    evidence = ROOT / "evidence"
    receipts = []
    for name, prefix, received in OBSERVATIONS:
        result = json.loads((evidence / name / "result.json").read_text(encoding="utf-8-sig"))
        if not result.get("event_id", "").startswith(prefix) or not result.get("sns_message_id"):
            raise ValueError("Event/message identity mismatch: " + name)
        receipts.append({
            "event_id": result["event_id"], "sns_message_id": result["sns_message_id"],
            "received_at": received, "received_at_precision": "minute",
            "evidence_reference": "Original inbox email matched by event_id; SNS message ID copied from the corresponding test result. User confirmed the displayed date, time, and CST timezone. Original email retained privately.",
            "source": "User-confirmed manual observation; not an automatically inspected email or screenshot",
        })
    folders = [evidence / name for name in BASE_RUNS] + [evidence / row[0] for row in OBSERVATIONS]
    summary = evaluate(folders, receipts)
    receipt_path = evidence / "email-receipts-confirmed.json"
    report_path = evidence / "acceptance-summary.json"
    for path in (receipt_path, report_path):
        if path.exists():
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            shutil.copy2(path, path.with_name(path.stem + "-backup-" + stamp + path.suffix))
    receipt_path.write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
    report_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: summary[key] for key in (
        "status", "functional_success_percent", "remediation_success_percent",
        "email_receipt_samples", "email_max_upper_bound_seconds", "failures", "pending")}, indent=2))
    print("Receipt records:", receipt_path)
    print("Full report:", report_path)
    print("Minute precision preserved. Keep original inbox messages/screenshots for review.")
    raise SystemExit(0 if summary["status"] == "PASS" else 2)


if __name__ == "__main__":
    main()
