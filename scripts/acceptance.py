"""Evaluate selected live test runs. Missing evidence stays PENDING; no AWS calls."""
import argparse
import json
import math
from datetime import datetime, timedelta
from pathlib import Path

LIMITS = {"storage_restore_seconds": 600, "network_detection_seconds": 1800,
          "network_recovery_seconds": 1800, "sns_acceptance_seconds": 300}
REQUIRED = {"test-iam": 1, "test-storage": 1, "test-permitted": 1,
            "test-remediation": 3, "test-network": 3}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}


def delivery_interval(published, received, precision="second"):
    """Return conservative delivery bounds; minute display is not an exact second."""
    if received.utcoffset() is None or published.utcoffset() is None:
        raise ValueError("Timezone required")
    if precision not in ("minute", "second"):
        raise ValueError("Unsupported receipt precision")
    if precision == "minute" and (received.second or received.microsecond):
        raise ValueError("Minute observation must begin at the displayed minute")
    end = received + timedelta(minutes=1) if precision == "minute" else received
    lower = (received - published).total_seconds()
    upper = (end - published).total_seconds()
    if upper < 0 or (precision == "minute" and upper == 0):
        raise ValueError("Receipt interval precedes publication")
    lower = max(0.0, lower)
    state = "PASS" if upper <= 900 else "FAIL" if lower > 900 else "PENDING"
    return {"precision": precision, "lower_seconds": lower, "upper_seconds": upper,
            "upper_bound_is_exclusive": precision == "minute", "status": state}


def evaluate(folders, receipts):
    if not isinstance(receipts, list) or not all(isinstance(x, dict) for x in receipts):
        raise ValueError("Receipts must be a JSON array of objects")
    counts = {k: 0 for k in REQUIRED}
    samples = {k: [] for k in LIMITS}
    runs, failures, pending = [], [], []
    events = {}
    for folder in sorted(set(Path(x).resolve() for x in folders)):
        if not folder.is_dir():
            raise ValueError("Run directory does not exist: " + str(folder))
        command = read(folder / "run.json").get("command")
        if command not in REQUIRED:
            raise ValueError("Select only named acceptance test runs: " + str(folder))
        execution, result = read(folder / "execution.json"), read(folder / "result.json")
        passed = (execution.get("script_completed") is True and
                  (result.get("automated_checks") == "PASSED" or
                   (command == "test-storage" and result.get("status") == "REJECTED" and
                    result.get("block_public_access_attribution") is True)))
        if command == "test-iam":
            passed = passed and result.get("expected_denial") is True and result.get("control_read_denied") is True
        if execution.get("script_completed") is False:
            failures.append(str(folder))
        elif not passed:
            pending.append(str(folder) + ": complete result evidence missing")
        counts[command] += int(passed)
        runs.append({"folder": str(folder), "command": command, "passed": passed})
        if passed and command in ("test-remediation", "test-network"):
            expected = ("storage_restore_seconds", "sns_acceptance_seconds") if command == "test-remediation" else (
                "network_detection_seconds", "network_recovery_seconds", "sns_acceptance_seconds")
            for metric in expected:
                value = result.get("metrics", {}).get(metric)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0:
                    samples[metric].append(value)
                else:
                    pending.append(str(folder) + ": missing/invalid " + metric)
            if result.get("event_id"):
                if result["event_id"] in events:
                    pending.append(str(folder) + ": duplicate event ID across test runs")
                events[result["event_id"]] = (folder, result)
            else:
                pending.append(str(folder) + ": event ID missing for email correlation")
    for command, minimum in REQUIRED.items():
        if counts[command] < minimum:
            pending.append(f"{command}: {counts[command]}/{minimum} passing runs")
    metrics = {}
    for name, limit in LIMITS.items():
        values = samples[name]
        state = "PENDING" if not values else "PASS" if max(values) <= limit else "FAIL"
        metrics[name] = {"target_max_seconds": limit, "samples": len(values), "observed_max": max(values) if values else None, "status": state}
        if state == "FAIL":
            failures.append(name)
    email_bounds = []
    for event_id, (folder, result) in events.items():
        matching = [x for x in receipts if x.get("event_id") == event_id and x.get("sns_message_id") == result.get("sns_message_id")]
        if len(matching) != 1:
            pending.append(str(folder) + ": one matching manual inbox receipt required")
            continue
        receipt = matching[0]
        try:
            received = datetime.fromisoformat(receipt["received_at"].replace("Z", "+00:00"))
            # Publication time comes from recorded Lambda output, never a user-supplied start time.
            records = read(folder / "response-logs.json")
            publication = next(x for x in records if x.get("event_id") == event_id and x.get("sns_message_id") == result.get("sns_message_id"))
            published = datetime.fromisoformat(publication["published_at"].replace("Z", "+00:00"))
            if received.utcoffset() is None or published.utcoffset() is None or not (receipt.get("evidence_file") or receipt.get("evidence_reference")):
                raise ValueError("Timezone and private evidence reference required")
            bounds = delivery_interval(published, received, receipt.get("received_at_precision", "second"))
            bounds.update(event_id=event_id, published_at=publication["published_at"],
                          received_at_display=receipt["received_at"],
                          evidence_reference=receipt.get("evidence_file") or receipt.get("evidence_reference"))
            email_bounds.append(bounds)
            if bounds["status"] == "FAIL":
                failures.append(event_id + ": inbox delivery exceeded 900 seconds")
            elif bounds["status"] == "PENDING":
                pending.append(event_id + ": minute-level interval crosses the 900-second target; inspect precise received headers")
        except (KeyError, TypeError, ValueError, StopIteration):
            pending.append(event_id + ": invalid or incomplete inbox evidence")
    total = len(runs)
    passes = sum(x["passed"] for x in runs)
    remediation = [x for x in runs if x["command"] == "test-remediation"]
    return {"status": "FAIL" if failures else "PENDING" if pending else "PASS",
            "functional_success_percent": 100 * passes / total if total else None,
            "remediation_success_percent": 100 * sum(x["passed"] for x in remediation) / len(remediation) if remediation else None,
            "metrics": metrics, "email_receipt_samples": len(email_bounds),
            "email_max_seconds": max(x["upper_seconds"] for x in email_bounds) if email_bounds and all(x["precision"] == "second" for x in email_bounds) else None,
            "email_max_upper_bound_seconds": max(x["upper_seconds"] for x in email_bounds) if email_bounds else None,
            "email_delivery_bounds": email_bounds,
            "failures": failures, "pending": pending, "runs": runs,
            "note": "100% functional and remediation success required in the selected acceptance batch. Include all attempts; do not omit failures. Email timestamps are human evidence, not an automated guarantee. Minute-level observations are evaluated as intervals; email_max_upper_bound_seconds is a bound, not an exact latency. Evidence references may be user-confirmed original inbox records; review retained emails/screenshots separately."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="append", required=True, help="Evidence directory; repeat for every acceptance attempt")
    parser.add_argument("--receipts", type=Path, help="Private JSON array of manual inbox receipts")
    parser.add_argument("--output", type=Path, default=Path("evidence/acceptance-summary.json"))
    args = parser.parse_args()
    result = evaluate(args.run, read(args.receipts) if args.receipts else [])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "PASS" else 2)


if __name__ == "__main__":
    main()
