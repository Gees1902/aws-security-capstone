# Evidence checklist

- Capture the architecture diagram and CloudFormation Outputs after deployment.
- Capture the test role's permissions and the expected audit-access denial.
- Capture all four S3 public access flags before the policy rejection test.
- Save the proposed public policy and rejection details. Attribute the rejection to Block Public Access or record the attribution gap.
- For remediation, save requested settings, immediate state when observable, restored settings, Lambda logs, and received email.
- Automatic restoration may finish before a console screenshot is possible. Use captured API results and CloudTrail event details to establish the initial change, and label the screenshot accordingly.
- Save duplicate replay output and permitted-change logs. Check the inbox for unexpected messages and record the observation interval.
- For the group test, capture the baseline, the Config history entry showing noncompliance, the received email, the removed rule, and the later compliant evaluation.
- A before/after screenshot can show stored test evidence or the AWS resource history when the current state has already changed. Identify which view it represents.
- Run collect again until the relevant CloudTrail records are available. Record a gap if expected records never arrive.
- Export function logs and required audit objects before cleanup deletes the log group.
- Record cleanup output, any retained bucket, final resource checks, and actual costs after billing updates.
- Fill in test-report.md using actual results. Retain failures and link retests. Do not replace pending outcomes with expected outcomes.

## Suggested screenshot names

Use names such as `T01-IAM-denied.png`, `T02-S3-before.png`, `T02-policy-rejected.png`, `T03-S3-restored.png`, `T03-remediation-email.png`, `T04-duplicate-replay.png`, `T05-permitted-change.png`, `T06-SG-noncompliant.png`, `T06-network-email.png`, `T07-SG-compliant.png`, and `T08-cleanup.png`.
