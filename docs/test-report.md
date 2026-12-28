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

## Enhancement acceptance — live results pending

| New check | Required evidence | Status |
| --- | --- | --- |
| Budget configuration | Account-wide monthly amount, actual/forecast thresholds, email recipient | NOT RUN |
| Approved maintenance | Approval reference, expiry, REVIEW_REQUIRED result, redacted received alert | NOT RUN |
| Maintenance end | All four S3 flags restored and control cleared | NOT RUN |
| Recovery | Only controlled SSH rule removed, other rules preserved, fresh COMPLIANT evaluation | NOT RUN |
| Quantitative batch | Three remediation runs, three network runs, one each IAM/storage/permitted run; all attempts included | NOT RUN |
| Timing and delivery | Acceptance summary plus correlated private email receipts | NOT RUN |

Follow [enhancements.md](enhancements.md). Attach new live evidence separately from historical lab evidence. Offline test results verify software logic and do not satisfy the live rows above.
