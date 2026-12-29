# IAM design

## Deployment identity

Use your existing authorized lab provisioning identity. It needs CloudFormation operations and permission to create, update, and remove the resources in template.json. These include IAM roles and inline policies, role passing to Lambda and Config, S3 buckets and policies, CloudTrail trails, EC2 VPCs/security groups, Config recording/rules, Lambda functions and invocation permissions, EventBridge rules, SNS, DynamoDB, CloudWatch alarms, and log groups. Preflight also needs the corresponding Config, CloudTrail, and STS read calls. Cleanup needs deletion permissions on lab resources and optionally audit objects.

Provisioning authority is separate from the limited runtime and test roles. The package does not attach AdministratorAccess or change the deployment identity's permissions. Organization SCPs, permission boundaries, or service quotas can require adjustments by your account administrator. 

TestPrincipalArn accepts an IAM user or IAM role ARN. For an assumed-role
session, provide the underlying IAM role ARN, including its full path,
rather than the STS session ARN. The deployment identity must be allowed
to assume the created test role. The demonstrated deployment used an
authorized IAM user.

## Response role

- Read and write public access settings on TestBucket only.
- Read security group configuration using ec2:DescribeSecurityGroups.
- Read items in EventTable; update event-state items with a condition excluding the reserved `CONTROL#S3` operator key. No PutItem or DeleteItem grant.
- Publish to Alerts only.
- Create log streams and write events in the response log group only.

## Config role when the lab creates a recorder

- Use regional `ec2:Describe*` discovery and the required `config:ListDiscoveredResources`, `config:GetComplianceDetailsByConfigRule`, and `config:PutEvaluations` grants. This is a broad metadata-read grant; review it before production use.
- Inspect the audit bucket ACL and list that bucket.
- Write Config records under the lab's designated audit prefix.

## Test role

- Read and modify the test bucket's policy/public access settings and inspect whether it is empty.
- Add and remove inbound rules on the test group only.
- Read network attachment metadata, Config evaluations, and CloudTrail event history.
- Read response logs, inspect the topic's subscriptions, and invoke the lab response function to verify event replay behavior.
- Access to audit-bucket settings and the reserved maintenance-control record is excluded. Live test-iam validation confirmed both reads
  were denied.

Describe operations, CloudTrail LookupEvents, and Config evaluation reads use Resource '*' where the API requires or exposes account-level metadata. The recorder's discovery permissions therefore cover regional security-group metadata. Mutation permissions are bound to the designated resources. The test role intentionally permits controlled simulation within the lab. It was removed with the main stack during cleanup on December 28, 2026.

## Separate operator controls

Maintenance-control writes are not granted to runtime or test roles. See [operator permissions](operator-permissions.md) for the bounded operator workflow and [the enhancement guide](enhancements.md) for deployment and live verification.

## Verified permission checks

Live validation confirmed that the limited test role was denied access
to the audit bucket's public access settings and the reserved maintenance
control record. These checks demonstrate the tested restrictions; they
do not establish that every possible unauthorized action is denied.

Approved maintenance was tested for the designated identity and bucket.
The control record was cleared after secure settings were restored.
Offline tests also verified that changes from an unapproved actor remain
subject to normal restoration during a maintenance window.

The separate budget deployment required billing-management permissions
on the authorized provisioning identity. No budget-management permissions
were added to the response or test roles.

See [operator permissions](operator-permissions.md) for maintenance and
recovery authority, and the [validation report](test-report.md) for
observed results and limitations.

The lab-created roles were removed with the main stack during cleanup.
Permissions documented here describe the tested design and requirements
for future redeployment.