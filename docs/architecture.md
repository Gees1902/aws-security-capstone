# Architecture

The lab uses a single AWS account and Region, with us-east-1 as the default. S3, Config, Lambda, EventBridge, SNS, CloudTrail, and DynamoDB operate as managed services outside the lab VPC. The VPC contains an unattached test security group. No application, instance, public subnet, or NAT gateway is required for these tests.

```mermaid
flowchart TD
    S3["Test S3 bucket"] --> Trail["CloudTrail management events"]
    Trail --> BucketRule["EventBridge bucket change filter"]
    BucketRule --> Response["Response Lambda"]
    Response -->|"Restore restrictions"| S3
    subgraph VPC["Lab VPC"]
        SG["Unattached security group"]
    end
    SG --> Config["Config restricted SSH rule"]
    Config --> ConfigRule["EventBridge noncompliance filter"]
    ConfigRule --> Response
    Response --> State["DynamoDB event tracking"]
    Response --> Topic["SNS email notifications"]
    Response --> Logs["CloudWatch response logs"]
    Trail --> Audit["Dedicated audit S3 bucket"]
    Config --> Audit
```

## Storage protection

The test bucket starts with encryption, bucket-owner-enforced ownership, and all four Block Public Access flags enabled. The empty-bucket public-policy test verifies rejection. A separate test disables only the bucket's BlockPublicPolicy flag. The response checks the current bucket settings, restores all four flags when needed, verifies the result, and publishes an SNS message. Account-level settings are retained. Actual public exposure is not needed to demonstrate restoration.

## Network monitoring

The baseline has no inbound rules. The controlled violation is public TCP port 22 from 0.0.0.0/0. Config's INCOMING_SSH_DISABLED rule evaluates the designated group. EventBridge filters by account, Region, Config rule, resource type, resource id, and NON_COMPLIANT status. Lambda rechecks the current rules before publishing. Removing the prohibited rule is the network recovery task.

## False positives and duplicate handling

S3 events are filtered by event source, successful write action, account, Region, and bucket name. The handler ignores its own role's changes. Current-state validation suppresses compliant or stale events. DynamoDB tracks each event id with a conditional processing lease and expiry. A completed event is skipped on redelivery. Saved response results support notification retries after successful restoration.

This reduces duplicate work. Distinct events describing the same overlapping change can still produce duplicate messages under concurrency. A crash between SNS publication and marking the event complete can repeat the message. This is an at-least-once workflow with best-effort event delivery, not an exactly-once guarantee. Delay or loss in event delivery remains a limitation to document. A future pilot could add scheduled reconciliation and target delivery dead-letter queues.

## Timeliness and failure visibility

Recording is continuous. Notifications use event-driven routing. Measure event time, Lambda observed_at, SNS publication, and inbox receipt. Test polling allows up to ten minutes for S3 remediation and up to twenty minutes for a Config evaluation. These are lab timeout settings rather than service guarantees. Lambda raises operational failures for retry and logs them. A CloudWatch Errors alarm publishes to SNS when the function reports failures. Alarm email also depends on a confirmed subscription.

## Implementation boundaries

New Config recorders record all security groups in the Region because recording is configured by resource type. The rule evaluates only the test group. Existing active continuous recording can be reused without changing it. CloudTrail captures account management activity in the selected Region, including activity outside the lab. The response role can change only public access settings on the designated test bucket. The test role can change only the designated bucket policy/settings and security group ingress. See permissions.md for required wildcard read permissions.
