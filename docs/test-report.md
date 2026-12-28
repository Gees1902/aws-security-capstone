# Validation report

Status at package creation is NOT RUN IN AWS. Replace pending fields with observed evidence after running the lab.

## Environment and implementation

Record the account alias, Region, stack name, deployment identity role, test role, deployment time, template version or Git commit, and Config ownership mode. Describe differences from the approved proposal. The added scope includes automated S3 remediation and alert accuracy tests.

## Results

| Test | Expected outcome | Actual outcome | Evidence directory | Screenshot |
| --- | --- | --- | --- | --- |
| IAM restriction | Test role denied audit bucket setting access | Pending | Pending | Pending |
| Public policy | Public policy rejected by Block Public Access | Pending | Pending | Pending |
| S3 restoration | Four flags restored and SNS publication recorded | Pending | Pending | Pending |
| Email receipt | Remediation message received in confirmed inbox | Pending | Pending | Pending |
| Duplicate replay | DUPLICATE result and no repeated correction | Pending | Pending | Pending |
| Permitted change | NO_CHANGE with no remediation publication | Pending | Pending | Pending |
| Network violation | CloudTrail action, fresh NON_COMPLIANT result, and alert | Pending | Pending | Pending |
| Network recovery | Rule removed and fresh COMPLIANT result | Pending | Pending | Pending |
| Cleanup | Lab resources removed and retained records accounted for | Pending | Pending | Pending |

## Timing

| Scenario | Change timestamp UTC | Detection timestamp UTC | Restoration timestamp UTC | Email receipt UTC | Elapsed time |
| --- | --- | --- | --- | --- | --- |
| S3 restoration | Pending | Pending | Pending | Pending | Pending |
| Network violation | Pending | Pending | Manual recovery | Pending | Pending |

Use CloudTrail eventTime and response observed_at along with the inbox timestamp. Note the precision of the inbox timestamp and computer clock. A successful SNS API response confirms publication acceptance. Record actual inbox delivery separately. Test timeouts are evaluation limits for this lab.

## Failures and retests

Record the failed run, expected result, observed error, root cause, corrective action, and replacement run. Preserve unsuccessful runs so the report shows how the final configuration was validated.

## Actual costs

Record the billing period, recorded usage, actual posted charges, data source, and attribution method. Include Config, CloudTrail, Lambda, EventBridge, SNS, CloudWatch, DynamoDB, and S3. If other projects use the same account, distinguish account totals from attributable project usage. Cost allocation tags must be activated before relying on them. Record any retained storage charges and delayed billing updates. Compare actual charges with the proposal's $50 AWS allowance. The proposal's labor valuation is an estimated economic cost and is separate from AWS charges.

## Limitations

Evaluate event delivery delays, best-effort delivery, possible duplicate messages at the SNS/completion boundary, failed-target visibility, the small number of controlled scenarios, and the finite permitted-change observation window. Discuss that Config recording is regional by resource type even though the evaluation scope is one group. The lab does not establish organization-wide compliance or prevent every kind of public exposure.

## Future pilot recommendations

Consider periodic reconciliation, EventBridge/Lambda dead-letter handling, stronger workflow coordination, more misconfiguration types, centralized multi-account logging, approved change windows, and formal alert latency objectives. Tie recommendations to actual observed limitations and costs.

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
