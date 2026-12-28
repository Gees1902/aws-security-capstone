# Enhancement changes

## Changed existing files

- `src/response.py`: read the operator control, validate approval context, exact changer identity, and expiry, keep notifications during maintenance, record separate observation/restoration/publication times, tolerate null request parameters.
- `scripts/build_template.py`: exclude the reserved control key from response-state writes; preserve the working Config discovery/evaluation grant and explicit recorder startup setting.
- `scripts/lab.py`: start the lab-owned recorder, handle null collector parameters, enforce an empty secure remediation baseline, and save distinct live-test timings and expected IAM-denial results.
- `requirements.txt`: include the browser-login CRT dependency.
- `infrastructure/template.json`: regenerated from the updated source.
- `tests/test_response.py`: extend the original response regressions with maintenance and timestamp cases.
- `docs/permissions.md`, `docs/runbook.md`, `docs/test-report.md`: record changed grants, recovery instructions, and pending live acceptance.

## New files

- `scripts/operator_controls.py`: status, maintenance start/end, and bounded recovery.
- `scripts/response_check.py`: pure public-SSH check for recovery verification.
- `scripts/acceptance.py`: selected-run acceptance report with explicit pending evidence.
- `infrastructure/budget.json`: optional account-wide monthly email budget.
- `tests/test_enhancements.py`: recovery, acceptance, and infrastructure guard tests.
- `docs/enhancements.md`, `docs/operator-permissions.md`, and `README-enhancements.md`.

## Validation boundary

Local regression tests and CloudFormation linting are run for this package. No AWS calls were made by tests or deployment. The budget has not been created. No new email delivery, spending amount, approved-change behavior, or recovery outcome is claimed. Exact compatibility with the current GitHub repository is unverified because its source could not be retrieved through the available connection.

## Suggested remaining schedule

Allow one work session to compare source and review permissions/change sets, one to deploy and run maintenance/recovery checks, and one to complete the repeated acceptance batch and evidence review. Reserve an additional session for IAM, Config, or email troubleshooting. These are planning allowances, not completed work or fixed course dates.
