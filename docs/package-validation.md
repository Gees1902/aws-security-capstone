# Package validation

## Offline validation completed

- The updated regression suite passed 44 offline tests using fake AWS
  clients. Coverage includes restoration, permitted changes, duplicate
  replay, notification retries, event filtering, public SSH detection,
  approved maintenance, recovery guards, acceptance reporting, and
  minute-level email timestamp handling.
- Python source compilation and generated CloudFormation template
  linting were completed during package preparation.
- Local test results establish software behavior under the tested
  conditions; they do not independently prove live AWS outcomes.

## Live validation completed

The corrected lab was deployed in us-east-1 and validated
December 27–28, 2026.

- The nine-run acceptance batch passed: one IAM test, one storage-policy
  test, one permitted-change test, three remediation tests, and three
  network tests.
- Functional and remediation success rates were both 100% for the
  selected batch.
- Six email receipts were manually confirmed. Minute-level inbox
  timestamps produced a maximum conservative delivery upper bound of
  247.21 seconds, within the 900-second acceptance target.
- Approved maintenance produced REVIEW_REQUIRED, preserved alerting,
  and ended with all four S3 protections restored and the control
  record cleared.
- Standalone recovery verified the secure baseline with no remaining
  public SSH. No test rule required removal during that invocation.
- The $25 monthly account-wide budget configuration and verified
  recipient were confirmed. Spending-triggered notification delivery
  was not tested.

## Cleanup and evidence preservation

The main lab stack, retained audit bucket, and separate budget stack
were deleted December 28, 2026. Before cleanup, 211 audit files and
13 event-tracking records were exported privately.

Source code, documentation, and reviewed screenshots are maintained in
GitHub. Raw evidence and original emails remain private. The deployed
resources are no longer operating.

## Remaining limitations

The selected acceptance batch reported no failures or pending items.
That result does not establish production readiness, continuous
protection, or organization-wide compliance.

Final billing reconciliation remains pending. The observed $3.49 was
account-wide pre-tax service charges, not a separately established
capstone cost.

See the [validation report](test-report.md) for results, timings,
failures and retests, costs, limitations, and future recommendations.
