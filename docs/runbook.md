# Response runbook

## Investigate an email

1. Record the receipt time and save a screenshot showing the subject, resource, event id, event time, and action.
2. Match the resource against the CloudFormation outputs.
3. Inspect the corresponding CloudTrail event for actor, API action, timestamp, and request parameters. Run collect again if the event has not arrived.
4. Open the response log group in CloudWatch. Search for the event id and read its final action.

## S3 restoration

RESTORED means Lambda read changed settings, wrote all four flags as true, and read them again successfully. Inspect the bucket's Permissions page and the before/after JSON. A successful API write alone does not establish the cause of the original change. Investigate the actor separately.

For a failed response, read the CloudWatch alarm and response logs. Check function IAM permissions, bucket identity, EventBridge metrics, function invocation permissions, SNS subscription state, DynamoDB access, throttling, and CloudTrail logging. Correct the cause and repeat the affected test. Preserve the failed run and link the replacement run in the report.

To restore settings manually using your authorized lab identity, replace the bucket name with the exact TestBucket output.

```powershell
aws s3api put-public-access-block --bucket YOUR-TEST-BUCKET --public-access-block-configuration 'BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true' --profile $LabProfile
aws s3api get-public-access-block --bucket YOUR-TEST-BUCKET --profile $LabProfile
```

## Network recovery

NETWORK_ALERT means the current designated group's rules still permit public SSH. Inspect CloudTrail and AWS Config before changing the group. The automated network test removes its test rule even when a later check fails. If a process interruption prevented cleanup, remove only the matching test rule from the unattached group using the console or this command.

```powershell
aws ec2 revoke-security-group-ingress --group-id YOUR-TEST-GROUP --protocol tcp --port 22 --cidr 0.0.0.0/0 --region us-east-1 --profile $LabProfile
```

Wait for a new COMPLIANT evaluation and capture it. A screenshot of the rule removal does not establish Config's reevaluation result.

## Deployment failures

Inspect the CloudFormation Events tab for the earliest failed resource. Correct permissions, Config ownership, quotas, or account policy constraints. For an initial ROLLBACK_COMPLETE stack, remove that failed lab stack in CloudFormation before retrying deployment. AuditBucket uses Retain, so a rollback may leave that bucket behind. Record its physical name in stack events and inspect it before removal. Avoid repeatedly deploying failed stacks without reviewing retained resources and charges.

## Cleanup verification

Export the evidence and required logs. Run cleanup. Confirm the stack is deleted and inspect the Region for the test bucket, group, VPC, Lambda, EventBridge rules, Config rule, SNS topic, DynamoDB table, log group, alarm, and lab-created roles. When a recorder was reused, it remains managed by its original owner. Record any retained audit bucket and its eventual deletion. Review billing after usage has posted and record delayed charges.

## Enhanced maintenance and secure recovery

The operator-only maintenance window, exact test-rule recovery, and deployment rollback procedure are documented in [the enhancement guide](enhancements.md). Run `scripts/operator_controls.py maintenance-end --profile gloria` to restore verified S3 flags and end a window, or `scripts/operator_controls.py recover --profile gloria` for bounded lab recovery. Use the approved operator identity; these are not test-role commands. These procedures have offline coverage but require live validation before being recorded as proven operational recovery.
