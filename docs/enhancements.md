# Enhancement implementation and deployment guide

## Status and scope

This update implements spending-notification infrastructure, a short-lived approved-maintenance control, timestamp-based acceptance reporting, and guarded recovery commands in the saved capstone source. Offline test results accompany the package. No AWS deployment, budget notification delivery, maintenance test, or new recovery test has been performed by this update. Existing live results remain historical evidence. This source was derived from the original project copy available in this conversation; the current GitHub source could not be fetched because the connection failed certificate verification. Compare with your current VS Code project before merging.

## 1. Merge and validate locally

Keep a backup or commit of your current project. Compare changes in VS Code before copying files. Preserve your current README edits, LinkedIn link, screenshots, environment, and evidence. The package change list is in `CHANGELOG-enhancements.md`.

Run from the project root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\build_template.py
aws cloudformation validate-template --template-body file://infrastructure/template.json --profile gloria --region us-east-1
aws cloudformation validate-template --template-body file://infrastructure/budget.json --profile gloria --region us-east-1
```

The existing code corrections are included: regional Config discovery/evaluation permissions, null-safe collector access, and explicit recorder startup. `StartedOnCreate: false` changes can require recorder replacement. Inspect a CloudFormation change set before updating an existing stack; do not switch recorder ownership. Keep an already shared recorder under its existing management. Plan additional time for IAM and Config troubleshooting.

For a lab-owned recorder, the deployment script now starts it explicitly after successful stack creation/update. If a previous failed deployment left a recorder stopped, start and verify it before rerunning preflight. For a reused recorder, do not change it through this package.

## 2. Preview the main-stack changes

Keep the original `CreateConfigRecorder` value. The following example preserves existing parameters, including the email and test-principal ARN. It previews changes without executing them:

```powershell
aws cloudformation create-change-set --stack-name capstone-security --change-set-name enhancements-preview --change-set-type UPDATE --template-body file://infrastructure/template.json --parameters ParameterKey=AlertEmail,UsePreviousValue=true ParameterKey=TestPrincipalArn,UsePreviousValue=true ParameterKey=CreateConfigRecorder,UsePreviousValue=true --capabilities CAPABILITY_IAM --profile gloria --region us-east-1
aws cloudformation describe-change-set --stack-name capstone-security --change-set-name enhancements-preview --profile gloria --region us-east-1 --no-cli-pager
```

Wait for `CREATE_COMPLETE` on the change set. Inspect replacements and IAM changes. Resolve unexpected replacements before executing. A deleted lab needs a fresh deployment using the README deployment instructions instead of this UPDATE change set.

After reviewing the change set:

```powershell
aws cloudformation execute-change-set --stack-name capstone-security --change-set-name enhancements-preview --profile gloria --region us-east-1
aws cloudformation wait stack-update-complete --stack-name capstone-security --profile gloria --region us-east-1
```

If you manage the lab-owned recorder, verify it and start it if stopped:

```powershell
aws configservice start-configuration-recorder --configuration-recorder-name capstone-security-recorder --profile gloria --region us-east-1
aws configservice describe-configuration-recorder-status --profile gloria --region us-east-1 --no-cli-pager
```

Capture the completed stack status, recorder status, and updated function. CloudFormation validation and offline tests do not establish that the deployment will succeed under your account's permissions.

## 3. Spending notifications

`infrastructure/budget.json` creates a separate optional budget stack. It uses an account-wide monthly cost budget with email notifications at actual spend greater than 80% and 100%, and forecasted spend greater than 100%. The default monthly threshold is $25, a configurable operational alert threshold. It is independent of the project's $56 AWS estimate over ten weeks and includes unrelated account charges. There is no tag filter requiring cost-allocation-tag activation.

Choose the threshold for your account, substitute your email, and deploy:

```powershell
$AlertEmail = "YOUR-EMAIL-ADDRESS"
aws cloudformation deploy --template-file infrastructure/budget.json --stack-name capstone-security-budget --parameter-overrides AlertEmail=$AlertEmail MonthlyLimitUSD=25 --profile gloria --region us-east-1
```

This uses direct AWS Budgets email subscribers, separate from the security SNS topic. Your provisioning identity needs Budgets permissions; the Lambda and test roles do not receive billing permissions. Check the resulting amount, notification rules, and email address in Billing and Cost Management. Capture those settings. Do not incur charges intentionally to trigger a message. Record delivery only if an actual alert arrives.

Budgets updates and billing data are delayed. Notifications do not stop resources or enforce a hard spending cap. Reconcile actual charges at closure. The separate budget stack survives deletion of the lab stack; retain it for monitoring or delete it explicitly when no longer wanted.

## 4. Approved-change safeguards

Normal mode enforces all four S3 public access restrictions. A separate operator can create a maintenance record for the exact test bucket. The record requires a change-approval reference, the operator's STS identity, the exact approved changer IAM user/role ARN, and an expiry of at most 15 minutes. The default window is five minutes. The tool requires an empty test bucket and a verified secure starting state.

The Lambda reads this reserved DynamoDB control record. During an active window, only changes by the approved principal receive `REVIEW_REQUIRED`; other actors remain subject to normal restoration. For the approved actor, it reports `REVIEW_REQUIRED` and publishes an alert for weakened settings instead of changing them. Compliant changes still produce `NO_CHANGE`. Account, region, bucket, self-event, and duplicate checks remain active. There is no permanent administrator exemption or approval flag trusted from incoming events.

```powershell
$ChangePrincipalArn = "YOUR-IAM-USER-OR-ROLE-ARN"
.\.venv\Scripts\python.exe scripts\operator_controls.py maintenance-start --profile gloria --ticket CHG-001 --minutes 5 --change-principal-arn $ChangePrincipalArn
.\.venv\Scripts\python.exe scripts\operator_controls.py status --profile gloria
```

Replace the principal placeholder with the exact IAM identity used to make the approved change. For an assumed role, use its underlying IAM role ARN including its full path, not the STS session ARN. If omitted, the approved changer defaults to the stack test role. Use a real approval reference in operational use. This records approval context; it does not implement an independent two-person approval system. An administrator must authorize the operator identity separately. Do not grant operator-control writes to the test or response roles. The runtime may read the control item but may not update it. Its event-state update permission excludes `CONTROL#S3`.

End every window explicitly:

```powershell
.\.venv\Scripts\python.exe scripts\operator_controls.py maintenance-end --profile gloria
```

Ending maintenance restores and verifies the secure S3 flags before removing the control record. Expiry is checked by application time, independently of DynamoDB TTL deletion. Expiry restores enforcement for the next matching event; it does not schedule a write to existing settings. If the operator is interrupted, use recovery immediately. A handler already in flight can finish a mutation when a window starts; quiesce other testing first. Use this feature only in the isolated lab until concurrency and operational approval are reviewed.

To validate approved-change behavior live, start from an empty test bucket and keep account-level restrictions enabled. During an approved window, change only `BlockPublicPolicy` to false using the same bounded lab procedure, verify `REVIEW_REQUIRED` and its email, and always run `maintenance-end` to restore the baseline. Use the approved identity for that change. Do not use the ordinary `test-remediation` command during maintenance: it expects automatic restoration and would time out. This deliberate weakening should be supervised and must not be performed against a production bucket. Offline tests cover the decision logic without weakening an AWS resource.

## 5. Acceptance targets

These are proposed lab acceptance thresholds, not promised service guarantees. Review them with the stakeholder before the final acceptance batch.

| Measure | Target and definition |
| --- | --- |
| Functional success | 100% of all selected acceptance attempts pass; include failures. |
| S3 restoration success | 100% of selected remediation attempts pass restoration and duplicate replay checks. |
| Storage restoration | No more than 600 seconds from the local change start to Lambda's verified-restoration timestamp. |
| Network detection | No more than 1,800 seconds from the local change start to observed fresh Config noncompliance. |
| Network recovery | No more than 1,800 seconds from removal start to observed fresh Config compliance. |
| SNS publication acceptance | No more than 300 seconds from function observation to successful SNS publish response. This is not inbox latency. |
| Email receipt | No more than 900 seconds after SNS publication, supported by a correlated manual inbox receipt. |
| Minimum sample | Three passing storage-remediation runs, three passing network runs, and one passing IAM, storage-policy, and permitted-change run each. |

The scripts record separate `observed_at`, `restored_at`, and `published_at` timestamps. Live test results contain timing measurements, event IDs, and SNS message IDs. Local-to-AWS measurements depend on clock synchronization; synchronize the workstation and investigate negative or implausible intervals. Polling introduces observation delay. Do not reuse the older 24.4-second whole-test duration as a restoration measurement.

The updated `test-iam` also verifies that the limited test role cannot read the operator-control item; preserve `denied-control-access.json`. Run tests sequentially using the README commands after deployment. Do not run them during maintenance. Preserve every attempt in the chosen acceptance batch. Old result files without the new timing fields are marked PENDING.

Create a private JSON array of inbox receipts under `evidence/email-receipts.json`:

```json
[
  {
    "event_id": "ACTUAL-EVENT-ID",
    "sns_message_id": "ACTUAL-SNS-MESSAGE-ID",
    "received_at": "2026-12-27T12:05:00-06:00",
    "evidence_file": "private-email-screenshot.png"
  }
]
```

Replace all example values with observed data. Use the email's received timestamp with timezone, not the time you opened it. The tool checks correlation and timestamps; a reviewer must inspect the referenced screenshot or email record. Do not publish the private receipts or raw email.

Select each actual test folder explicitly, repeating `--run` for every attempt:

```powershell
.\.venv\Scripts\python.exe scripts\acceptance.py --run evidence/YOUR-TEST-FOLDER --run evidence/YOUR-NEXT-TEST-FOLDER --receipts evidence/email-receipts.json --output evidence/acceptance-summary.json
```

Exit code 0 means PASS; exit code 2 means PENDING or FAIL. The report distinguishes insufficient evidence from a failed target. A full passing report requires all test categories, required samples, valid timings, and matched manual email evidence. The report evaluates the selected batch only; it cannot discover omitted runs or verify inbox screenshots automatically.

## 6. Recovery and rollback

The operational recovery command restores a known secure baseline. It never reapplies insecure pre-remediation settings.

```powershell
.\.venv\Scripts\python.exe scripts\operator_controls.py recover --profile gloria
```

It reads resource identifiers from the completed stack, refuses an attached security group or nonempty test bucket, removes only TCP 22 / `0.0.0.0/0` carrying the exact `Capstone controlled test` description, restores and verifies all four bucket restrictions, clears the maintenance record, and checks remaining public SSH. Other rules are preserved and flagged for review if they still expose SSH. It does not claim immediate AWS Config compliance; wait for a fresh COMPLIANT evaluation and capture it separately.

If a Lambda update causes unexpected behavior: stop further testing; preserve logs; quiesce in-flight activity; use a maintenance window if the handler is functioning; run secure-baseline recovery; review the cause; restore a previously tested source version through CloudFormation; rerun affected tests. CloudFormation deployment rollback and resource-state recovery are separate actions. Do not delete the event table to clear failures or reapply a whole stack just to restore bucket flags.

If the function itself cannot process the maintenance record, an authorized operator may temporarily disable only the stack's S3 event-routing rule, preserve its prior state, wait for in-flight activity, perform recovery, and re-enable it after fixing the cause. Do not disable account-wide CloudTrail or a shared Config recorder. Verify response behavior after resuming.

Live recovery validation should remove the controlled SSH test rule, preserve unrelated rules, restore all S3 restrictions, clear maintenance, and show fresh Config compliance. Add screenshots and a result narrative to `docs/test-report.md`.

## 7. Permissions and evidence

See `docs/operator-permissions.md` for the separate operator permission requirements. Keep the existing email subscription confirmed. Preserve logs and operator evidence before cleanup. Update the progress report only after deployment and live tests provide proof. Do not label these enhancements live-complete based solely on offline tests.

Additional screenshots: budget thresholds; updated stack/function; maintenance approval/status; REVIEW_REQUIRED log and redacted email; maintenance-end secure flags; recovery result and fresh compliance; acceptance report with actual timings; and updated source/test results. Record any pending email delivery without fabricating evidence.

## References

- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-budgets-budget.html
- https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html
- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-config-configurationrecorder.html
- https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/specifying-conditions.html
