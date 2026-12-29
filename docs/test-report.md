# Validation report

Live AWS validation was completed December 27–28, 2026. The final
nine-run acceptance batch passed with 100% functional and remediation
success, six manually confirmed email receipts, and no failed or pending
acceptance items. The updated offline suite passed 44 tests.

The main lab stack, retained audit bucket, and separate budget stack
were deleted after evidence preservation. These results describe the
tested deployment, not a currently operating service. Final billing
reconciliation remains pending.

## Environment and implementation

| Item | Recorded implementation |
| --- | --- |
| Environment | Authorized AWS lab account using synthetic data |
| Region | us-east-1 |
| Main stack | capstone-security |
| Budget stack | capstone-security-budget |
| Deployment profile | gloria |
| Deployment identity | Authorized IAM user; account identifiers omitted from public documentation |
| Test identity | Separate CloudFormation-created test role |
| Initial deployment | December 27, 2026, Central Time |
| Final validation and cleanup | December 28, 2026, Central Time |
| Config ownership | Lab-created recorder and delivery channel; no existing recorder was reused |
| Test resources | Empty S3 test bucket and unattached security group |
| Infrastructure | Generated CloudFormation template with Python deployment and test scripts |
| Source repository | https://github.com/Gees1902/aws-security-capstone |
| Implementation checkpoint | b19d76d — committed implementation and initial evidence after live validation |

The implementation combined S3 public access protection, CloudTrail
logging, Config evaluation, EventBridge routing, Lambda response,
SNS email notifications, DynamoDB event tracking, and CloudWatch logs.

Enhancements incorporated during the project included an account-wide
monthly notification budget, time-limited maintenance controls tied to
an approved identity, quantitative acceptance reporting, and secure-baseline
recovery. Deployment corrections addressed Config permissions, recorder
startup, and null-safe evidence collection.

The lab-created Config recorder was stopped before retrying stack
deletion after a delivery-channel deletion failure. Audit records and
event-tracking records were exported privately before resource removal.
Public screenshots were reviewed for personal information and account
identifiers.

## Results

| Test | Expected outcome | Actual outcome | Evidence | Screenshot |
| --- | --- | --- | --- | --- |
| IAM restriction | Test role denied protected access | PASSED: audit-bucket settings and maintenance-control reads denied | Saved IAM denial responses | [IAM test](../screenshots/05-iam-boundary-test.png) |
| Public policy | Public policy rejected by Block Public Access | PASSED: rejection attributed to Block Public Access | Storage-test result and rejection response | [Policy rejection](../screenshots/07-public-policy-rejected.png) |
| S3 restoration | Four flags restored and SNS publication recorded | PASSED in three remediation runs | Before/after settings and response logs | [Remediation result](../screenshots/16-storage-remediation-result.png) |
| Email receipt | Notification received in confirmed inbox | Six test emails manually confirmed; received times recorded with minute precision | Private email-receipts-confirmed.json and retained emails | [Restoration email](../screenshots/17-storage-restoration-email.png) |
| Duplicate replay | Duplicate recognized without repeated correction | PASSED in remediation replay checks | Saved duplicate-replay.json records | [Replay result](../screenshots/16-storage-remediation-result.png) |
| Permitted change | Compliant change requires no restoration | Automated checks PASSED; no new alert observed during the manual observation window | Permitted-change result and logs | [Permitted change](../screenshots/20-permitted-change-test.png) |
| Network violation | Fresh NON_COMPLIANT result and alert | PASSED in three network runs; alert emails received. CloudTrail exports retained for separate correlation review | Noncompliant evaluations, response logs, and private audit export | [Noncompliance](../screenshots/11-ssh-noncompliant.png) |
| Network recovery | Test rule removed and fresh COMPLIANT result | PASSED in three network runs | After-state and compliant evaluations | [Compliance restored](../screenshots/13-ssh-compliance-restored.png) |
| Cleanup | Lab resources removed and records preserved | Main stack, retained audit bucket, and budget stack deleted; 211 audit files and 13 event records exported privately | Local exports and deletion confirmations | [Main stack](../screenshots/36-main-stack-deleted.png), [audit bucket](../screenshots/37-audit-bucket-deleted.png), [budget](../screenshots/38-budget-stack-deleted.png) |

## Timing

The following measurements summarize the first remediation and network
runs. The full acceptance report contains measurements for all six runs.

| Measure | S3 remediation, run 1 | Network test, run 1 |
| --- | --- | --- |
| Storage restoration | 11.82 seconds | Not applicable |
| Network detection | Not applicable | 179.87 seconds |
| Network compliance recovery | Not applicable | 96.45 seconds |
| SNS publication acceptance | 1.46 seconds | 2.63 seconds |
| Inbox received time, UTC | December 28, 2026, 03:48; minute precision | December 28, 2026, 04:03; minute precision |

SNS publication acceptance is separate from inbox delivery. Six email
receipts were manually confirmed. Because inbox timestamps displayed
minutes, delivery was evaluated using time intervals rather than invented
exact seconds. The maximum conservative delivery upper bound across the
six receipts was 247.21 seconds, within the 900-second target.

The nine-run acceptance batch passed with 100% functional and remediation
success. Raw evidence and original emails remain private.

## Failures and retests

The issues below occurred during development, validation, or cleanup.
They are separate from the final nine-run acceptance batch, which
reported no failures. Preserve unsuccessful-run evidence alongside the
corrected results.

| Issue | Observed problem | Corrective action | Verified outcome |
| --- | --- | --- | --- |
| Config permissions | Evaluations reported AccessDeniedException, and security-group discovery initially returned no resources | Added the required Config actions and regional EC2 discovery permissions; incorporated the corrections into the deployment source | The corrected lab deployed successfully, and three network detection/recovery runs passed |
| Evidence collector | Explicit null requestParameters caused a NoneType error; the network filter also incorrectly checked bucketName | Used null-safe parameter handling and matched EC2 events by groupId | Collection completed without a traceback; exported-event correlation remains a separate review task |
| Expired credentials | AWS commands and collection failed after the login session expired | Reauthenticated with aws login using the gloria profile | Identity verification and subsequent collection succeeded |
| Command entry | Commands pasted onto existing terminal text caused argument or syntax errors | Cleared the command line and reran each command separately | The affected commands subsequently completed; parsing errors were not counted as executed acceptance tests |
| Windows audit export | Some Config object names contained characters unsupported in Windows filenames | Downloaded objects under safe hashed filenames and recorded their original S3 keys in a manifest | 211 audit files downloaded with zero reported failures |
| Stack deletion | CloudFormation reported DELETE_FAILED for the Config delivery channel while the lab recorder remained active | Stopped the lab-owned recorder and retried stack deletion | The deletion waiter completed, and the main-stack lookup confirmed that the stack no longer existed |

The final local regression suite passed 44 tests. The selected acceptance
batch passed all nine runs: one IAM test, one storage-policy test, one
permitted-change test, three remediation tests, and three network tests.

## Actual costs

On December 28, 2026, the AWS Bills view displayed $3.49 in account-wide
pre-tax service charges before cleanup. Other projects shared the
account. This observation does not establish the capstone's exact cost,
and it must not be presented as a capstone-only total.

| Cost measure | Amount or status |
| --- | --- |
| Account-wide billing observation before cleanup | $3.49 in pre-tax service charges |
| Capstone-only actual AWS charges | Not separately established |
| Revised 10-week AWS planning allowance | $56 |
| Planned labor valuation | $2,500; estimated economic cost, not an AWS charge |
| Planned internet allocation | $40 |
| Project estimate before contingency | $2,596 |
| Planned contingency, 10% | $259.60 |
| Total project estimate | $2,855.60 |
| Estimated cash outlay, excluding valued labor and its contingency | $105.60 |
| Final billing reconciliation | Pending |

The $56 AWS estimate supersedes the earlier $50 allowance referenced in
the original proposal. Planning estimates are not actual posted charges.
A reliable AWS cost variance cannot be calculated until attributable
capstone charges are established.

The main lab stack, retained audit bucket, and separate budget stack were
deleted on December 28, 2026. The audit bucket's contents were exported
before deletion. Review subsequent billing updates for delayed charges;
cleanup does not remove charges already incurred. Other account
resources and their costs are outside this capstone cleanup.

The $25 monthly budget was an account-wide notification threshold,
separate from the 10-week project estimate. Its configuration and
recipient verification were demonstrated. Delivery of a spending-triggered
budget alert was not tested.

## Limitations

- Validation covered selected scenarios in an isolated, single-region
  lab. It does not establish organization-wide security, regulatory
  compliance, or production readiness.
- Three remediation runs and three network runs provide a limited
  repeatability sample, not a statistical reliability guarantee.
- CloudTrail delivery, Config evaluations, and email notifications are
  asynchronous. Recorded polling observations may include detection
  delay.
- SNS publication acceptance is separate from inbox receipt. Six email
  receipts were manually confirmed using event identifiers. Their
  minute-level timestamps support conservative delivery bounds, not
  exact arrival-second measurements.
- Duplicate-event handling reduced repeated processing in the tested
  scenarios. Publication retries can still produce duplicate messages.
- The permitted-change observation window cannot prove that no delayed
  notification will ever arrive.
- Config recorded security-group resources regionally, although the
  evaluation rule targeted the designated test group. The discovery
  permission grant included regional metadata access.
- Maintenance controls were limited to the designated bucket, approved
  identity, change reference, and expiry. They did not implement an
  independent two-person approval workflow.
- Maintenance expiry resumes normal enforcement for the next matching
  event; expiry alone does not schedule restoration of an existing
  weakened setting. Explicit maintenance-end restoration was tested.
- Standalone recovery verified an already-secure baseline. No test rule
  needed removal during that invocation. Network-test rule removal was
  demonstrated separately.
- CloudTrail exports were preserved, but complete event-to-test
  correlation was not established solely by successful collection.
- Capstone-only costs were not separately attributed. Formal
  accessibility testing and broader end-user usability testing were
  not completed.
- The demonstrated resources have been removed. Saved results describe
  the tested deployment rather than a currently operating service.

## Future pilot recommendations

1. Validate deployment and cleanup in a dedicated pilot account.
   Automate stopping the lab-owned Config recorder before deleting its
   delivery channel, and test recovery from partial deletion failures.

2. Add periodic reconciliation so configuration drift can be detected
   even when an event is delayed or missed. Include a scheduled check
   after maintenance expiry.

3. Evaluate failed-event destinations or dead-letter handling for
   EventBridge and Lambda. Test notification failures, retries, and
   duplicate-message behavior.

4. Strengthen maintenance governance with independent approvals,
   explicit ownership, concurrency controls, and tested escalation
   procedures before production adoption.

5. Expand acceptance testing across more repetitions, failure cases,
   workload conditions, and supported misconfiguration types. Retain
   unsuccessful attempts when assessing reliability.

6. Improve cost attribution through an agreed account or allocation
   strategy, then reconcile posted charges against the $56 AWS estimate.
   Review budget thresholds using actual pilot usage.

7. Review instructions and alerts with intended users, including
   accessibility needs and different levels of technical experience.

8. Review regional data handling, retention, access permissions, and
   centralized logging requirements before expanding to additional
   accounts or Regions.

Approved maintenance, quantitative acceptance targets, budget
configuration, and secure-baseline recovery are implemented lab
enhancements. These recommendations address their remaining operational
limitations rather than presenting them as unbuilt features.

## ## Enhancement acceptance — verified results

Validation completed December 27–28, 2026, Central Time.

| Check | Observed result |
| --- | --- |
| Offline regression tests | 44 tests passed. |
| Nine-run acceptance batch | PASS: one IAM, one storage-policy, one permitted-change, three remediation, and three network tests. |
| Functional success | 100% for the selected acceptance batch. |
| Remediation success | 100% for the selected acceptance batch. |
| Email delivery | Six receipts manually confirmed against test events. |
| Email timing | Maximum conservative delivery upper bound: 247.21 seconds, within the 900-second target. Inbox timestamps had minute-level precision. |
| Budget configuration | $25 monthly account-wide budget; actual-spend thresholds of 80% and 100%, forecast threshold of 100%, and verified recipient. Spending-alert delivery was not tested. |
| Approved maintenance | REVIEW_REQUIRED notification received; maintenance ended with all four S3 protections restored and the control record cleared. |
| Standalone recovery | Secure baseline verified: all four S3 protections enabled and no public SSH remaining. No test rule required removal during this invocation. |
| Final closure | Actual-cost reconciliation and AWS cleanup remain pending. |

The acceptance report contained no failures or pending items for its
selected test batch. This does not establish continuous protection or
complete project closure. Original emails and raw evidence remain private.

![Offline test results](../screenshots/32-offline-tests-44-passed.png)

![Acceptance report](../screenshots/33-acceptance-report-pass.png)

Follow [enhancements.md](enhancements.md). Attach new live evidence separately from historical lab evidence. Offline test results verify software logic and do not satisfy the live rows above.
