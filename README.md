# Mitigating Common Cloud Storage Misconfigurations in AWS Web
# AWS Security Controls and Monitoring

This is a AWS cloud security lab that prevents selected unsafe storage changes, detects unrestricted SSH access, sends email notifications, and automatically restores weakened S3 public access protections.

Built by **Gloria Page** as an **IT Specialist capstone**, this project demonstrates preventive controls, configuration monitoring, event-driven response, and evidence-based validation. It uses an isolated test environment with synthetic data and no production workloads.

## Starting architecture

![AWS security monitoring and remediation architecture](docs/architecture.svg)

See the [architecture notes](docs/architecture.md) for design details.

| Service | Purpose |
| --- | --- |
| Amazon S3 | Empty test bucket with encryption and public access restrictions, plus a separate audit bucket |
| AWS IAM | Separate configuration-recording, response, and test roles |
| Amazon VPC and security groups | Dedicated VPC and unattached security group for controlled network tests |
| AWS CloudTrail | Regional management-event logging |
| AWS Config | Continuous security-group recording and a restricted-SSH evaluation scoped to the test group |
| Amazon EventBridge | Route matching events to the response function |
| AWS Lambda | Check current state, restore S3 protections, and publish applicable notifications |
| Amazon SNS | Deliver email notifications to a confirmed subscription |
| Amazon DynamoDB | Track event identifiers to reduce repeated processing |
| Amazon CloudWatch | Response logs and function-error monitoring |
| AWS CloudFormation | Provision and remove lab resources |

### Response behavior

- **Storage:** a matching successful change triggers a current-state check. Weakened public access settings are restored and verified before a restoration notification is published.
- **Network:** a noncompliant evaluation triggers a current-state check and notification. The test script or administrator removes the SSH rule. The response Lambda does not automatically remove it.
- **Alert accuracy:** resource matching, self-event filtering, current-state checks, and event tracking reduce unnecessary responses. They do not guarantee exactly-once notification delivery.

## The Problem

Cloud settings can change quickly, and a small configuration mistake can expose information or allow unnecessary administrative access. Manual reviews may miss these changes or discover them after the risk has increased. Administrators also need useful alerts, a record of what happened, and clear recovery instructions.

This capstone addresses that problem through a controlled AWS demonstration. It combines storage restrictions, configuration evaluation, activity logging, email alerts, and a narrowly scoped automated response. The goal is to demonstrate a repeatable detection-and-response workflow and support its results with evidence.

## What I built

I built a CloudFormation-based lab with an encrypted test bucket, a separate audit bucket, a dedicated network test group, configuration monitoring, event routing, an automated response function, and email notifications. Python scripts prepare the environment, run controlled tests, and collect evidence. Supporting materials include an architecture diagram, deployment instructions, a response runbook, a validation report, and a cost estimate.

The storage workflow restores selected weakened public access restrictions. The network workflow detects unrestricted SSH access and sends an alert; the test script or administrator removes the rule. These workflows demonstrate different response responsibilities.

## Decisions I made

| Decision | Reason and tradeoff |
| --- | --- |
| Use an isolated lab with synthetic data | Demonstrate security behavior without placing production information at risk. |
| Keep the test bucket empty and the security group unattached | Limit the impact of deliberate test changes. |
| Use CloudFormation and Python | Make deployment and testing repeatable, while documenting corrections discovered in the live lab. |
| Separate recording, response, and test roles | Define responsibilities and restrict where test and response actions apply. The Config discovery grant still requires review. |
| Automatically restore selected S3 settings | Demonstrate a bounded response that can verify the resulting settings. Network-rule removal remains a separate recovery action. |
| Check current state and track event identifiers | Reduce stale responses and repeated processing without claiming exactly-once delivery. |
| Record actual observations separately from estimates | Avoid treating script completion, SNS acceptance, or a planning budget as proof of every requirement. |

## What broke during the process and how I fixed it

| Issue encountered | Diagnosis and correction | Verification or remaining work |
| --- | --- | --- |
| Config evaluations failed with `AccessDeniedException` | The role lacked `config:PutEvaluations`. I updated the role permissions. | Later evaluation status showed a successful evaluation. Preserve the source-policy correction. |
| No security groups appeared in Config discovery | Recorder settings alone did not establish successful resource discovery. I checked recorder health and investigated denied EC2 discovery actions. | Discovery later listed the test group. Reconcile the working permissions with CloudFormation. |
| Recorder startup needed a separate deployment step | The working deployment used `StartedOnCreate: false`, followed by an explicit recorder start. | Verify recorder status after every deployment. Automating this sequence remains follow-up work. |
| Evidence collection raised a `NoneType` error | Some events contained an explicit null `requestParameters`. I used `(event.get("requestParameters") or {})` before accessing nested values. | Collection subsequently returned an evidence folder without a traceback. Export coverage still needs review. |
| Python code was entered in PowerShell and a subsequent edit caused a syntax error | The correction belonged in `scripts/lab.py`, with valid Python syntax, rather than at the PowerShell prompt. | A later collection run completed. Verify the saved source before rerunning. |
| Browser-login credentials needed a local dependency | The walkthrough required `botocore[crt]` in the local Python environment. | Preserve the dependency when using that authentication method. |


Console changes do not update the deployment source automatically. The corrections below must be checked in the generator and scripts before claiming a clean, reproducible redeployment.

## Result

### Final validation results

- 44 offline tests passed.
- The nine-run acceptance batch passed: one IAM test, one storage-policy
  test, one permitted-change test, three remediation tests, and three
  network tests.
- Functional and remediation success rates were both 100% for this batch.
- Six email receipts were manually confirmed. Minute-level timestamps
  produced a maximum delivery upper bound of 247.21 seconds.
- Budget configuration, approved maintenance, and secure-baseline
  recovery were verified separately.
- The main lab stack, retained audit bucket, and separate budget stack
  were deleted on December 28, 2026.
- Before cleanup, 211 audit files and 13 event-tracking records were
  exported privately.
- The billing view showed $3.49 in account-wide pre-tax service charges.
  Capstone-only costs were not separately established, and final billing
  reconciliation remains pending.

![Offline test results](screenshots/32-offline-tests-44-passed.png)

![Acceptance report](screenshots/33-acceptance-report-pass.png)

The [validation report](docs/test-report.md) is the place to record final evidence, exact timings, and unresolved gaps. A script completion message alone does not prove every acceptance requirement.

The screenshots below document the tested AWS deployment, security
controls, approved maintenance, acceptance results, and cleanup.
The lab resources have been removed; these images record historical
validation rather than the health of a currently operating service.

## Implementation & Proof of Screenshot

| Evidence | What it demonstrates |
| --- | --- |
| [Deployment completed](screenshots/03-deployment-complete.png) | The deployment returned the created lab resource identifiers. |
| [IAM boundary test](screenshots/05-iam-boundary-test.png) | The test role was denied access to audit-bucket settings and the maintenance-control record. |
| [Public access settings](screenshots/06-s3-public-access-settings.png) | All four test-bucket public access restrictions were enabled. |
| [Public policy rejected](screenshots/07-public-policy-rejected.png) | Block Public Access rejected the attempted public policy. |
| [Storage remediation and replay](screenshots/16-storage-remediation-result.png) | Automated restoration passed and a repeated event returned DUPLICATE. |
| [Restoration email](screenshots/17-storage-restoration-email.png) | The restoration notification reached the inbox. |
| [Permitted change](screenshots/20-permitted-change-test.png) | Automated checks passed without a required restoration; inbox observation was recorded separately. |
| [SSH noncompliance](screenshots/11-ssh-noncompliant.png) | Config identified the controlled public SSH rule as noncompliant. |
| [Network alert email](screenshots/12-ssh-alert-email.png) | The corresponding SSH alert reached the inbox. |
| [Compliance restored](screenshots/13-ssh-compliance-restored.png) | Compliance returned after the test rule was removed. |
| [Network run 2](screenshots/13b-network-run2.png) and [run 3](screenshots/13c-network-run3.png) | Additional network validation runs passed. |
| [Remediation run 2](screenshots/16b-storage-remediation-run2.png) and [run 3](screenshots/16c-storage-remediation-run3.png) | Additional restoration and replay checks passed. |
| [Evidence collection](screenshots/22-evidence-collection.png) | The collector completed and saved local evidence for review. |
| [Budget configuration](screenshots/27-budget-notifications.png) | The $25 monthly account-wide budget, alert thresholds, and verified recipient were configured. |
| [Maintenance window](screenshots/28-approved-maintenance-window.png) | A time-limited maintenance record was created for the approved identity. |
| [Approved change and restoration](screenshots/29-approved-change-and-restoration.png) | REVIEW_REQUIRED was published, followed by restoration of secure bucket settings. |
| [Maintenance email](screenshots/30-approved-change-email.png) | The approved-change notification reached the inbox. |
| [Recovery verification](screenshots/31-recovery-verification.png) | All four S3 protections were enabled and no public SSH remained. No test rule required removal during this invocation. |
| [Offline tests](screenshots/32-offline-tests-44-passed.png) | The updated offline suite passed 44 tests. |
| [Acceptance report](screenshots/33-acceptance-report-pass.png) | The nine-run batch passed with six recorded email receipts and no failed or pending acceptance items. |
| [Costs before cleanup](screenshots/34-costs-before-cleanup.png) | Billing displayed $3.49 in account-wide pre-tax service charges, not a capstone-only total. |
| [Audit export](screenshots/35-audit-export-complete.png) | 211 audit files downloaded with zero reported failures. |
| [Main stack deleted](screenshots/36-main-stack-deleted.png) | The post-cleanup lookup confirmed the main stack no longer existed. |
| [Audit bucket deleted](screenshots/37-audit-bucket-deleted.png) | The retained AWS audit bucket was removed after export. |
| [Budget stack deleted](screenshots/38-budget-stack-deleted.png) | The separate budget stack no longer existed. |

### Interpretation of timing and delivery evidence

The first remediation run recorded 11.82 seconds for storage restoration
and 1.46 seconds for SNS publication acceptance. Publication acceptance
is separate from inbox delivery.

Six email receipts were manually confirmed. Minute-level inbox
timestamps produced a maximum conservative delivery upper bound of
247.21 seconds. This is not an exact arrival-time measurement.

Successful collection does not independently establish complete
CloudTrail event-to-test correlation. Raw records and original emails
remain private for further review.

See the [validation report](docs/test-report.md) for detailed results,
failures and retests, costs, limitations, and future recommendations.

## How to reproduce it

The demonstrated lab resources were removed after validation. Reproducing
the project requires a new deployment in an authorized AWS lab account.
Deployment starts billable services.

Use the corrected source in this repository. Run tests sequentially
against the designated lab resources, preserve the evidence, and follow
the cleanup procedure when finished.

### Prerequisites

- An authorized AWS lab account and provisioning permissions described
  in [permissions.md](docs/permissions.md).
- An AWS CLI installation supporting the authentication method configured
  for your named profile.
- Python 3, Git, and VS Code. The demonstrated local environment used
  Python 3.13.
- Project dependencies installed from requirements.txt, including
  botocore[crt] for the demonstrated browser-login configuration.
- PowerShell for the commands below.
- An email inbox for confirming SNS subscriptions and receiving alerts.
- Separately authorized operator permissions for maintenance and recovery,
  described in [operator-permissions.md](docs/operator-permissions.md).
- Appropriate billing-management permissions if deploying the optional
  budget stack.

Verify the account and Region before deployment. Keep credentials outside
the repository. The demonstrated profile was gloria, and the Region was
us-east-1; substitute your own authorized profile when reproducing.

Inspect existing Config recorders and CloudTrail trails before creating
resources. Use --reuse-config only when the existing recorder meets the
documented requirements, and preserve that ownership choice on updates.
Do not alter or remove shared infrastructure through this lab.

### Scope

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Role separation | Separate Config, response, and test roles; operator authority kept outside the runtime and test roles | test-iam and policy review |
| S3 protection | Four bucket Block Public Access settings and default encryption | test-storage and settings review |
| Activity logging | Regional CloudTrail management-event trail and dedicated audit bucket | collect, audit export, and event correlation review |
| Resource evaluation | Continuous security-group recording and a restricted-SSH rule scoped to the test group | test-network |
| Security alerts | EventBridge routes matching events to Lambda, which publishes applicable notifications to SNS | Response logs and manually verified inbox receipts |
| Automated storage response | Restore and verify the test bucket's public access restrictions | test-remediation |
| Alert accuracy | Resource filters, current-state checks, self-event filtering, and event-ID tracking | test-permitted, duplicate replay, and offline tests |
| Approved maintenance | Short-lived control tied to the designated bucket, approved identity, change reference, and expiry | operator_controls.py, controlled maintenance test, and REVIEW_REQUIRED email |
| Secure recovery | Restore all four bucket restrictions and remove only the specifically labeled SSH test rule | operator_controls.py recover; verify remaining rules and fresh Config compliance |
| Spending notifications | Optional, separate $25 monthly account-wide budget with actual and forecast thresholds | Review budget configuration and recipient verification; this is not a spending cap |
| Quantitative acceptance | Three remediation runs, three network runs, and one each of IAM, storage-policy, and permitted-change tests | acceptance.py with actual run directories and manual receipt records |
| Documentation and closure | Architecture, infrastructure source, runbook, validation report, costs, screenshots, evidence export, and cleanup | Documentation checklist and deletion confirmations |

A new deployment creates new resource identifiers and evidence directories.
Record fresh test outcomes and inbox timestamps rather than copying the
previous validation results.

The finalize_receipts.py helper records the original confirmed acceptance
batch. For a new validation batch, use acceptance.py with the new run
directories and newly observed receipt records.

See the [enhancement guide](docs/enhancements.md) for maintenance,
acceptance, budget deployment, and recovery details.

### Step 1 Open in VS Code

Extract this ZIP and use File > Open Folder to open `aws-security-capstone`. In Terminal > New Terminal choose PowerShell.

```powershell
aws --version
git --version
py --version
aws configure list-profiles
```

The demonstrated setup uses a named profile, `gloria`, with browser-based login. Substitute your own profile when reproducing the lab.

```powershell
$LabProfile = "gloria"
aws login --profile $LabProfile --region us-east-1
aws sts get-caller-identity --profile $LabProfile --no-cli-pager
```

For an IAM Identity Center profile, use its configured SSO connection instead:

```powershell
aws sso login --profile $LabProfile
aws sts get-caller-identity --profile $LabProfile --no-cli-pager
```

Choose the authentication method that matches the profile. An existing working credential profile can go directly to the identity check.

### Step 2 Prepare Python

The Lambda uses AWS's supplied boto3. The local deployment and test tool needs boto3 on your computer. Browser-login credentials also require the `botocore[crt]` dependency used during the walkthrough.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install "botocore[crt]"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\build_template.py
```

The offline tests use fake clients and require no AWS credentials. Regenerate `infrastructure/template.json` whenever you change `src/response.py`. Deploy also regenerates it automatically.

### Deployment corrections from live testing

Before reproducing the lab, reconcile these corrections with your current source files. Editing an AWS console policy does not update the CloudFormation generator. The earlier source review identified these areas as requiring reconciliation; this README update does not verify their current implementation.

1. **Config role permissions:** the working lab required regional EC2 discovery permissions and the Config actions `config:ListDiscoveredResources`, `config:GetComplianceDetailsByConfigRule`, and `config:PutEvaluations`. The working EC2 read statement used `ec2:Describe*` on `*`, restricted by `aws:RequestedRegion` to `us-east-1`. Preserve the audit-bucket delivery statements. This is a broader metadata-read grant, so document it rather than describing it as resource-specific read access.
2. **Recorder startup:** the successful deployment used `StartedOnCreate: false` on the created recorder, followed by an explicit start after stack creation. Preserve that two-stage process when using this version of the deployment tool.
3. **Collector null handling:** in `scripts/lab.py`, use `(event.get("requestParameters") or {})` before accessing `groupId` or `bucketName`. A default passed to `get()` alone does not replace an explicit JSON null.
4. **Local dependency:** preserve `botocore[crt]` in the local dependency setup when using browser-login credentials.

Make these changes in the source, regenerate the template, and rerun affected checks. These notes document required corrections; this README does not itself change the scripts.

### Step 3 Review the design and account

Open `docs/architecture.svg` and `docs/architecture.md`. Then inspect your account.

```powershell
.\.venv\Scripts\python.exe scripts\lab.py preflight --profile $LabProfile
```

This command saves account, trail, recorder, and delivery-channel information under `evidence`. If Config already exists, it reports a dependency that needs review. Reuse an active continuous recorder that covers `AWS::EC2::SecurityGroup` by adding `--reuse-config` to preflight and deployment. Existing Config settings are inspected and left in place. The created recorder records security groups across the Region, while the evaluation rule is limited to the designated test group. A dedicated lab account makes cost attribution easier.

Review existing trails because an additional trail can incur additional management-event copy charges. The lab creates its own logging trail so its event-driven S3 workflow has an explicit dependency.

### Step 4 Deploy

Provide the IAM user or IAM role ARN that your deployment profile uses. For an assumed role, use the underlying IAM role ARN with its full path, available in IAM. An STS assumed-role session ARN is a different value. The caller also needs `sts:AssumeRole` permission on the created test role. Provisioning permissions are described in `docs/permissions.md`.

```powershell
$AlertEmail = "pagegeesp18@gmail.com"
$TestPrincipalArn = "arn:aws:iam::123456789012:role/YOUR-LAB-ROLE"

.\.venv\Scripts\python.exe scripts\lab.py deploy `
    --profile $LabProfile `
    --email $AlertEmail `
    --test-principal-arn $TestPrincipalArn
```

The default stack is `capstone-security` in `us-east-1`. Replace the example account and role with your actual IAM principal. For a user, the ARN ends in `user/NAME`. For existing Config, append `--reuse-config`. Keep that ownership choice on subsequent deployments.

Deployment creates IAM roles and starts billable AWS services. Confirm the SNS subscription using the email from AWS. Test commands check that an email subscription is confirmed. Inspect the stack's Outputs in CloudFormation and save a screenshot.

You can also upload `infrastructure/template.json` in the CloudFormation console and enter its three parameters. Review the IAM capability acknowledgement. The deployment script performs the preflight checks for you when used from VS Code.

#### Verify the configuration recorder

For the recorder created by the default stack, start it after deployment if it is stopped:

```powershell
aws configservice start-configuration-recorder --configuration-recorder-name capstone-security-recorder --profile $LabProfile --region us-east-1
aws configservice describe-configuration-recorder-status --profile $LabProfile --region us-east-1 --no-cli-pager
```

Confirm `recording` is `true` and inspect any reported status errors. With a custom stack name, use the corresponding recorder name. With `--reuse-config`, verify the existing recorder instead of assuming the default lab name.

#### Recheck an existing deployment

```powershell
aws cloudformation describe-stacks --stack-name capstone-security --profile $LabProfile --region us-east-1 --query "Stacks[0].StackStatus" --output text --no-cli-pager
```

A complete stack status establishes deployment completion, not end-to-end control health. Verify recording, subscription status, and test evidence separately. If the stack has been deleted, review the source corrections before redeployment.

### Step 5 Run the tests one at a time

Run the tests sequentially so one experiment does not contaminate another's evidence.

```powershell
.\.venv\Scripts\python.exe scripts\lab.py test-iam --profile $LabProfile
.\.venv\Scripts\python.exe scripts\lab.py test-storage --profile $LabProfile
.\.venv\Scripts\python.exe scripts\lab.py test-remediation --profile $LabProfile
.\.venv\Scripts\python.exe scripts\lab.py test-permitted --profile $LabProfile
.\.venv\Scripts\python.exe scripts\lab.py test-network --profile $LabProfile
.\.venv\Scripts\python.exe scripts\lab.py collect --profile $LabProfile
```

Each invocation creates a timestamped evidence directory. Network evaluation can take several minutes. Collection searches the last 24 hours of CloudTrail records and the response logs. Repeat `collect` after delayed records arrive.

`test-storage` requires an empty test bucket and a public-policy rejection attributable to Block Public Access. An ambiguous AccessDenied result is marked for review. If a policy is unexpectedly accepted, the script immediately removes it and reports failure.

`test-remediation` changes only the test bucket's `BlockPublicPolicy` flag. It captures the request, waits for all four flags to be restored, finds the published remediation result, and replays the processed event id. The bucket remains empty and other restrictions stay enabled. Account-level restrictions are retained.

`test-network` verifies that the designated group is unattached, adds public SSH, waits for a fresh noncompliance evaluation and published alert, then removes the rule in a `finally` block and waits for compliance. Inspect AWS Config's resource history for before and after screenshots. If the process is interrupted or credentials expire, use the recovery instructions in `docs/runbook.md`.

An SNS message ID establishes that SNS accepted a publication. Actual email delivery and screenshots require your own observation. Fill in `docs/test-report.md` with that evidence. See the validation-status section above for demonstrated results and remaining evidence-review work.

### Step 6 Complete the report

Follow `docs/evidence-checklist.md`. Record expected versus observed outcomes, timestamps, detection and restoration times, actual costs, limitations, and recommendations. Keep raw evidence local by default. Redact account identifiers and email addresses in publicly shared screenshots.

### Step 7 Remove resources

Export the required evidence and audit records first. The default cleanup deletes the stack and retains the audit bucket for your report.

```powershell
.\.venv\Scripts\python.exe scripts\lab.py cleanup --profile $LabProfile
```

If you want the same cleanup command to permanently remove the audit records too, run it with this flag on the initial cleanup invocation.

```powershell
.\.venv\Scripts\python.exe scripts\lab.py cleanup --profile $LabProfile --purge-audit-data
```

If you already completed default cleanup, the output identifies the retained bucket. After exporting its contents, remove that exact bucket through S3 or the AWS CLI. Retained audit data can continue to incur storage charges until removed. Earlier failed deployments may also have retained audit buckets. Inventory those separately rather than assuming cleanup of the current stack removes them. The response log group and deduplication table are deleted with the stack, so export those records before cleanup.

## Troubleshooting reference

| Symptom | Check or corrective action |
| --- | --- |
| `(.venv)` appears before the terminal path | Normal indication that the Python virtual environment is active. Confirm the terminal is inside the project folder. |
| Login credentials expire | Repeat the login method configured for the named profile, then verify identity. |
| Boto3 reports a missing CRT dependency | Install `botocore[crt]` using the project's Python interpreter. |
| Network test keeps waiting for baseline compliance | Verify recording is active, the security group is discovered, and rule evaluations have no permission errors. |
| Config reports access denied | Inspect the Config service role and reconcile the live-test permission corrections with the deployment source. |
| Collector raises a `NoneType` error | Apply the null-safe `requestParameters` handling described above. |
| Email does not arrive | Confirm the subscription, inspect response logs and spam folders, and distinguish SNS publication acceptance from inbox receipt. |
| Relevant CloudTrail records are absent | Allow for delivery delay and repeat collection while the events remain within the collector's 24-hour lookback. |
| Cleanup fails | Review CloudFormation stack events and remaining resources. Export required records before removing retained audit data. |

## Cost estimate

The 10-week planning estimate carried forward from the capstone budget uses the following assumptions. These are historical budget assumptions, not a current pricing quotation, actual billing records, or guaranteed spending limits. Verify provider pricing before a future deployment.

| Component | Basis | Estimate (USD) |
| --- | --- | ---: |
| AWS Config recording | 9,000 continuous configuration items at $0.003 | $27 |
| AWS Config evaluations | 7,000 detective evaluations at $0.001 | $7 |
| CloudWatch | Project allowance | $5 |
| S3 | Storage and API request allowance | $5 |
| Lambda | Project allowance | $1 |
| SNS | Project allowance | $1 |
| DynamoDB | Project allowance | $1 |
| EventBridge | Project allowance | $1 |
| CloudTrail | Reserve for one additional copy of 400,000 management events at $2 per 100,000 | $8 |
| **AWS estimate** | | **$56** |

CloudTrail first-copy management-event trail delivery can be free. The $8 reserve accounts for a possible billable additional copy. S3 storage and requests remain separate. No CloudTrail Lake, Insights, or data-event usage is included. Other-service allowances do not imply the services are free or capped at those amounts.

The complete project estimate includes $2,500 in valued labor and $40 for internet connectivity. The $2,596 subtotal plus 10% contingency ($259.60) equals **$2,855.60**. Estimated cash outlay excluding student labor and its associated contingency is **$105.60**. Taxes are excluded and reconciled at closure.

Check account usage throughout testing. Recording covers security groups across the Region, even though the evaluation rule targets the test group. Retained audit storage may outlast the stack.

## Evidence and repository hygiene

Keep raw evidence local by default. Publish only reviewed, redacted copies and link them from the validation report. Remove credentials, unnecessary personal information, account identifiers, and SNS unsubscribe or subscription-management links from public evidence.

The repository's `.gitignore` should exclude `.venv/`, `__pycache__/`, `*.pyc`, local environment files, and raw `evidence/` records. Excluding a file does not remove it from earlier Git history.

## Limitations and future work

- A regional lab demonstrates selected controls, not complete cloud security or regulatory compliance.
- CloudTrail delivery, Config evaluation, and email delivery are asynchronous. Record observation windows rather than promising instant results.
- The Lambda restores selected S3 settings. It does not automatically remove network rules or remediate unrelated findings.
- Duplicate-event tracking reduces repeated processing. Retries and publication boundaries can still produce duplicate notifications.
- Finite observation of a permitted change cannot prove that no delayed notification will ever arrive.
- The empty bucket and unattached security group limit the test's impact. Production adoption requires a separate review of permissions, retention, exception handling, recovery, and ownership.
- Future work includes automating recorder startup in the deployment workflow, validating clean redeployment from corrected source, and improving evidence-to-requirement traceability.
- Peer-review enhancements remain proposed until implemented and tested: spending notifications, approved-change safeguards, quantitative acceptance targets, and a documented recovery procedure.
- The project is a lab demonstration. Production use requires stakeholder approval, operational ownership, and additional validation.

## Documentation

- [Architecture diagram](docs/architecture.svg)
- [Architecture notes](docs/architecture.md)
- [Provisioning permissions](docs/permissions.md)
- [Response and recovery runbook](docs/runbook.md)
- [Validation report](docs/test-report.md)
- [Evidence checklist](docs/evidence-checklist.md)

## Author

**Gloria Page** — AWS cloud engineering and cloud security.
### https://gloriapage.com/
### https://github.com/Gees1902/aws-security-capstone
### https://www.linkedin.com/in/gloriapage-cloudsec/

## Sources

- [S3 CloudTrail event names](https://docs.aws.amazon.com/AmazonS3/latest/userguide/cloudtrail-logging-s3-info.html)
- [S3 Block Public Access](https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html)
- [CloudTrail events in EventBridge](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-service-event-cloudtrail.html)
- [Restricted SSH Config rule](https://docs.aws.amazon.com/config/latest/developerguide/restricted-ssh.html)
- [Config recorder in CloudFormation](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-config-configurationrecorder.html)
- [CloudTrail bucket policy](https://docs.aws.amazon.com/awscloudtrail/latest/userguide/create-s3-bucket-policy-for-cloudtrail.html)

- [AWS CLI browser-based login](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html)
- [AWS Config pricing](https://aws.amazon.com/config/pricing/)
- [AWS CloudTrail pricing](https://aws.amazon.com/cloudtrail/pricing/)
- [Amazon CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/)
- [Amazon S3 pricing](https://aws.amazon.com/s3/pricing/)
- [AWS Lambda pricing](https://aws.amazon.com/lambda/pricing/)
- [Amazon SNS pricing](https://aws.amazon.com/sns/pricing/)
- [Amazon DynamoDB pricing](https://aws.amazon.com/dynamodb/pricing/)
- [Amazon EventBridge pricing](https://aws.amazon.com/eventbridge/pricing/)
