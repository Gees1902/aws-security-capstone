# Separate operator authority

Use an authorized lab provisioning identity for the operator tool. It must be separately approved for maintenance. The project does not attach an AdministratorAccess policy or change your identity's permissions.

Grant only what the operator workflow needs:

| Operation | Permission and scope |
| --- | --- |
| Resolve lab outputs | `cloudformation:DescribeStacks` on the specific stack ARN. |
| Establish caller identity | `sts:GetCallerIdentity`. |
| Read control | `dynamodb:GetItem` on EventTable, restricted with `ForAllValues:StringEquals` / `dynamodb:LeadingKeys` to `CONTROL#S3`. |
| Start/end maintenance | `dynamodb:PutItem` and `dynamodb:DeleteItem` on the same table, restricted to that same key. |
| Verify empty bucket and settings | `s3:ListBucket` and `s3:GetBucketPublicAccessBlock` on TestBucket only. |
| Restore settings | `s3:PutBucketPublicAccessBlock` on TestBucket only. |
| Check group and attachments | `ec2:DescribeSecurityGroups` and `ec2:DescribeNetworkInterfaces`, with regional conditions where appropriate. |
| Remove the controlled test rule | `ec2:RevokeSecurityGroupIngress` on the designated test-group ARN. The tool further checks the exact rule and description. |

The operator writes only a maintenance control item; it does not need permission to alter deduplication records. CloudTrail records AWS API activity, and the local tool stores results under the ignored `evidence/` directory. Approval references should not contain sensitive personal data. Separate operator credentials from test automation.

The response role may read the table and update event records but its UpdateItem grant excludes `CONTROL#S3`; it has no PutItem or DeleteItem grant. The test role has no DynamoDB control grants. For the operator LeadingKeys conditions, also require `Null: {"dynamodb:LeadingKeys": "false"}` so the condition key must exist. Review other attached policies and permission boundaries: these inline policies cannot remove broader permissions granted elsewhere.

The Config role now has the working regional `ec2:Describe*` metadata grant and the required Config actions. This is broader than resource-specific read access and must be documented and reviewed before production use. Mutations remain bounded to the designated lab resources.

Deploying the optional budget requires the appropriate AWS Budgets create/read/update/delete and notification/subscriber permissions for that budget. Budget authority belongs to the provisioning identity; it is not added to runtime or test roles. Organizational billing restrictions can require an administrator.
