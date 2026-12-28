# IAM design

## Deployment identity

Use your existing authorized lab provisioning identity. It needs CloudFormation operations and permission to create, update, and remove the resources in template.json. These include IAM roles and inline policies, role passing to Lambda and Config, S3 buckets and policies, CloudTrail trails, EC2 VPCs/security groups, Config recording/rules, Lambda functions and invocation permissions, EventBridge rules, SNS, DynamoDB, CloudWatch alarms, and log groups. Preflight also needs the corresponding Config, CloudTrail, and STS read calls. Cleanup needs deletion permissions on lab resources and optionally audit objects.

Provisioning authority is separate from the limited runtime and test roles. The package does not attach AdministratorAccess or change the deployment identity's permissions. Organization SCPs, permission boundaries, or service quotas can require adjustments by your account administrator. The IAM role ARN supplied as TestPrincipalArn must be your actual caller role, including any path. The caller must be allowed to assume the created TestRoleArn.

## Response role

- Read and write public access settings on TestBucket only.
- Read security group configuration using ec2:DescribeSecurityGroups.
- Read and update items in EventTable only.
- Publish to Alerts only.
- Create log streams and write events in the response log group only.

## Config role when the lab creates a recorder

- Describe security groups, rules, interfaces, VPCs, and tags.
- Inspect the audit bucket ACL and list that bucket.
- Write Config records under the lab's designated audit prefix.

## Test role

- Read and modify the test bucket's policy/public access settings and inspect whether it is empty.
- Add and remove inbound rules on the test group only.
- Read network attachment metadata, Config evaluations, and CloudTrail event history.
- Read response logs, inspect the topic's subscriptions, and invoke the lab response function to verify event replay behavior.
- Access to audit bucket settings is excluded. test-iam verifies this read restriction with an expected AccessDenied result.

Describe operations, CloudTrail LookupEvents, and Config evaluation reads use Resource '*' where the API requires or exposes account-level metadata. The recorder's discovery permissions therefore cover regional security-group metadata. Mutation permissions are bound to the designated resources. The test role intentionally permits simulation within the lab and should be removed with cleanup.
