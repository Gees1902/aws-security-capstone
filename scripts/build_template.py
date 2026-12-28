"""Build a deployable JSON CloudFormation template using the standard library."""
import json
import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def ref(name):
    return {"Ref": name}


def sub(value):
    return {"Fn::Sub": value}


def arn(name):
    return {"Fn::GetAtt": [name, "Arn"]}


def allow(actions, resource, **extra):
    return {"Effect": "Allow", "Action": actions, "Resource": resource, **extra}


def role(service, statements):
    return {"Type": "AWS::IAM::Role", "Properties": {
        "AssumeRolePolicyDocument": {"Version": "2012-10-17", "Statement": [{
            "Effect": "Allow", "Principal": {"Service": service}, "Action": "sts:AssumeRole"}]},
        "Policies": [{"PolicyName": "LabPermissions", "PolicyDocument": {
            "Version": "2012-10-17", "Statement": statements}}]}}


def build():
    r = {}
    bucket_properties = {
        "PublicAccessBlockConfiguration": dict.fromkeys(
            ["BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets"], True),
        "BucketEncryption": {"ServerSideEncryptionConfiguration": [{
            "ServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]},
        "OwnershipControls": {"Rules": [{"ObjectOwnership": "BucketOwnerEnforced"}]},
        "Tags": [{"Key": "Project", "Value": "AWS-Security-Capstone"}],
    }
    r["TestBucket"] = {"Type": "AWS::S3::Bucket", "Properties": bucket_properties}
    r["AuditBucket"] = {"Type": "AWS::S3::Bucket", "DeletionPolicy": "Retain",
                        "UpdateReplacePolicy": "Retain", "Properties": bucket_properties}
    trail_arn = sub("arn:${AWS::Partition}:cloudtrail:${AWS::Region}:${AWS::AccountId}:trail/${AWS::StackName}-trail")
    r["AuditPolicy"] = {"Type": "AWS::S3::BucketPolicy", "Properties": {
        "Bucket": ref("AuditBucket"), "PolicyDocument": {"Version": "2012-10-17", "Statement": [
            allow("s3:GetBucketAcl", arn("AuditBucket"), Principal={"Service": "cloudtrail.amazonaws.com"},
                  Condition={"StringEquals": {"aws:SourceArn": trail_arn}}),
            allow("s3:PutObject", sub("${AuditBucket.Arn}/cloudtrail/AWSLogs/${AWS::AccountId}/*"),
                  Principal={"Service": "cloudtrail.amazonaws.com"}, Condition={"StringEquals": {
                      "aws:SourceArn": trail_arn, "s3:x-amz-acl": "bucket-owner-full-control"}}),
            allow(["s3:GetBucketAcl", "s3:ListBucket"], arn("AuditBucket"),
                  Principal={"Service": "config.amazonaws.com"},
                  Condition={"StringEquals": {"aws:SourceAccount": ref("AWS::AccountId")}}),
            allow("s3:PutObject", sub("${AuditBucket.Arn}/config/AWSLogs/${AWS::AccountId}/Config/*"),
                  Principal={"Service": "config.amazonaws.com"}, Condition={"StringEquals": {
                      "aws:SourceAccount": ref("AWS::AccountId"), "s3:x-amz-acl": "bucket-owner-full-control"}}),
            {"Effect": "Deny", "Principal": "*", "Action": "s3:*",
             "Resource": [arn("AuditBucket"), sub("${AuditBucket.Arn}/*")],
             "Condition": {"Bool": {"aws:SecureTransport": "false"}}},
        ]}}}
    r["Trail"] = {"Type": "AWS::CloudTrail::Trail", "DependsOn": "AuditPolicy", "Properties": {
        "TrailName": sub("${AWS::StackName}-trail"), "IsLogging": True, "IsMultiRegionTrail": False,
        "IncludeGlobalServiceEvents": True, "EnableLogFileValidation": True,
        "S3BucketName": ref("AuditBucket"), "S3KeyPrefix": "cloudtrail",
        "EventSelectors": [{"IncludeManagementEvents": True, "ReadWriteType": "All"}],
    }}
    r["LabVpc"] = {"Type": "AWS::EC2::VPC", "Properties": {
        "CidrBlock": "10.90.0.0/24", "EnableDnsSupport": True,
        "Tags": [{"Key": "Name", "Value": sub("${AWS::StackName}-vpc")}]}}
    r["TestSecurityGroup"] = {"Type": "AWS::EC2::SecurityGroup", "Properties": {
        "GroupDescription": "Unattached capstone test group", "VpcId": ref("LabVpc"),
        "SecurityGroupIngress": [], "Tags": [{"Key": "Project", "Value": "AWS-Security-Capstone"}]}}
    r["ConfigRole"] = role("config.amazonaws.com", [
        allow("ec2:Describe*", "*", Condition={"StringEquals": {"aws:RequestedRegion": ref("AWS::Region")}}),
        allow(["config:ListDiscoveredResources", "config:GetComplianceDetailsByConfigRule", "config:PutEvaluations"], "*"),
        allow(["s3:GetBucketAcl", "s3:ListBucket"], arn("AuditBucket")),
        allow("s3:PutObject", sub("${AuditBucket.Arn}/config/AWSLogs/${AWS::AccountId}/Config/*"),
              Condition={"StringEquals": {"s3:x-amz-acl": "bucket-owner-full-control"}}),
    ])
    r["ConfigRole"]["Condition"] = "CreateRecorder"
    r["Recorder"] = {"Type": "AWS::Config::ConfigurationRecorder", "Condition": "CreateRecorder",
        "Properties": {"Name": sub("${AWS::StackName}-recorder"), "RoleARN": arn("ConfigRole"), "StartedOnCreate": False,
                       "RecordingGroup": {"AllSupported": False, "IncludeGlobalResourceTypes": False,
                                          "ResourceTypes": ["AWS::EC2::SecurityGroup"]},
                       "RecordingMode": {"RecordingFrequency": "CONTINUOUS"}}}
    r["Channel"] = {"Type": "AWS::Config::DeliveryChannel", "Condition": "CreateRecorder",
        "DependsOn": ["Recorder", "AuditPolicy"], "Properties": {
            "S3BucketName": ref("AuditBucket"), "S3KeyPrefix": "config"}}
    r["SshRule"] = {"Type": "AWS::Config::ConfigRule", "Condition": "CreateRecorder", "DependsOn": ["Channel"], "Properties": {
        "ConfigRuleName": sub("${AWS::StackName}-restricted-ssh"),
        "Scope": {"ComplianceResourceTypes": ["AWS::EC2::SecurityGroup"],
                  "ComplianceResourceId": ref("TestSecurityGroup")},
        "Source": {"Owner": "AWS", "SourceIdentifier": "INCOMING_SSH_DISABLED"}}}
    r["ExistingSshRule"] = {"Type": "AWS::Config::ConfigRule", "Condition": "ReuseRecorder",
                            "Properties": copy.deepcopy(r["SshRule"]["Properties"])}
    rule_value = {"Fn::If": ["CreateRecorder", ref("SshRule"), ref("ExistingSshRule")]}
    r["Alerts"] = {"Type": "AWS::SNS::Topic", "Properties": {"Subscription": [{
        "Protocol": "email", "Endpoint": ref("AlertEmail")}]}}
    r["EventTable"] = {"Type": "AWS::DynamoDB::Table", "Properties": {
        "BillingMode": "PAY_PER_REQUEST", "AttributeDefinitions": [{"AttributeName": "eventId", "AttributeType": "S"}],
        "KeySchema": [{"AttributeName": "eventId", "KeyType": "HASH"}],
        "TimeToLiveSpecification": {"AttributeName": "expiresAt", "Enabled": True}}}
    log_arn = sub("arn:${AWS::Partition}:logs:${AWS::Region}:${AWS::AccountId}:log-group:/aws/lambda/${AWS::StackName}-response:*")
    sg_arn = sub("arn:${AWS::Partition}:ec2:${AWS::Region}:${AWS::AccountId}:security-group/${TestSecurityGroup}")
    r["ResponseRole"] = role("lambda.amazonaws.com", [
        allow(["s3:GetBucketPublicAccessBlock", "s3:PutBucketPublicAccessBlock"], arn("TestBucket")),
        allow("ec2:DescribeSecurityGroups", "*"),
        allow("dynamodb:GetItem", arn("EventTable")),
        allow("dynamodb:UpdateItem", arn("EventTable"), Condition={"ForAllValues:StringNotEquals": {
            "dynamodb:LeadingKeys": ["CONTROL#S3"]}, "Null": {"dynamodb:LeadingKeys": "false"}}),
        allow("sns:Publish", ref("Alerts")),
        allow(["logs:CreateLogStream", "logs:PutLogEvents"], log_arn),
    ])
    r["ResponseLog"] = {"Type": "AWS::Logs::LogGroup", "Properties": {
        "LogGroupName": sub("/aws/lambda/${AWS::StackName}-response"), "RetentionInDays": 14}}
    r["Response"] = {"Type": "AWS::Lambda::Function", "DependsOn": "ResponseLog", "Properties": {
        "FunctionName": sub("${AWS::StackName}-response"), "Runtime": "python3.12", "Handler": "index.handler",
        "Role": arn("ResponseRole"), "Timeout": 45, "MemorySize": 128,
        "Environment": {"Variables": {"TEST_BUCKET": ref("TestBucket"), "SECURITY_GROUP": ref("TestSecurityGroup"),
            "CONFIG_RULE": rule_value, "ALERT_TOPIC": ref("Alerts"), "EVENT_TABLE": ref("EventTable"),
            "LAB_ACCOUNT": ref("AWS::AccountId"), "RESPONSE_ROLE_ARN": arn("ResponseRole")}},
        "Code": {"ZipFile": (ROOT / "src/response.py").read_text()},
    }}
    r["ResponseRetry"] = {"Type": "AWS::Lambda::EventInvokeConfig", "Properties": {
        "FunctionName": ref("Response"), "Qualifier": "$LATEST", "MaximumRetryAttempts": 2,
        "MaximumEventAgeInSeconds": 3600}}
    common = {"account": [ref("AWS::AccountId")], "region": [ref("AWS::Region")]}
    s3_pattern = {**common, "source": ["aws.s3"], "detail-type": ["AWS API Call via CloudTrail"], "detail": {
        "eventSource": ["s3.amazonaws.com"], "eventName": ["PutBucketPublicAccessBlock", "DeleteBucketPublicAccessBlock", "DeletePublicAccessBlock"],
        "errorCode": [{"exists": False}], "requestParameters": {"bucketName": [ref("TestBucket")]}}}
    config_pattern = {**common, "source": ["aws.config"], "detail-type": ["Config Rules Compliance Change"], "detail": {
        "configRuleName": [rule_value], "resourceId": [ref("TestSecurityGroup")],
        "resourceType": ["AWS::EC2::SecurityGroup"], "newEvaluationResult": {"complianceType": ["NON_COMPLIANT"]}}}
    for name, pattern in [("S3Changes", s3_pattern), ("ConfigChanges", config_pattern)]:
        r[name] = {"Type": "AWS::Events::Rule", "DependsOn": ["Trail", "ResponseRetry"], "Properties": {
            "State": "ENABLED", "EventPattern": pattern,
            "Targets": [{"Id": "LabResponse", "Arn": arn("Response"),
                         "RetryPolicy": {"MaximumEventAgeInSeconds": 3600, "MaximumRetryAttempts": 10}}]}}
        r[name + "Permission"] = {"Type": "AWS::Lambda::Permission", "Properties": {
            "FunctionName": ref("Response"), "Action": "lambda:InvokeFunction", "Principal": "events.amazonaws.com",
            "SourceArn": arn(name), "SourceAccount": ref("AWS::AccountId")}}
    r["ResponseErrors"] = {"Type": "AWS::CloudWatch::Alarm", "Properties": {
        "AlarmName": sub("${AWS::StackName}-response-errors"),
        "AlarmDescription": "Lab response failed. Inspect Lambda logs and correct the cause.",
        "Namespace": "AWS/Lambda", "MetricName": "Errors", "Statistic": "Sum", "Period": 60,
        "EvaluationPeriods": 1, "Threshold": 1, "ComparisonOperator": "GreaterThanOrEqualToThreshold",
        "TreatMissingData": "notBreaching", "Dimensions": [{"Name": "FunctionName", "Value": ref("Response")}],
        "AlarmActions": [ref("Alerts")]}}
    r["AlertPolicy"] = {"Type": "AWS::SNS::TopicPolicy", "Properties": {
        "Topics": [ref("Alerts")], "PolicyDocument": {"Version": "2012-10-17", "Statement": [
            allow("sns:Publish", ref("Alerts"), Principal={"Service": "cloudwatch.amazonaws.com"},
                  Condition={"StringEquals": {"aws:SourceAccount": ref("AWS::AccountId")}, "ArnEquals": {
                      "aws:SourceArn": sub("arn:${AWS::Partition}:cloudwatch:${AWS::Region}:${AWS::AccountId}:alarm:${AWS::StackName}-response-errors")}})
        ]}}}
    r["TestRole"] = role("unused.amazonaws.com", [
        allow(["s3:GetBucketPublicAccessBlock", "s3:PutBucketPublicAccessBlock", "s3:GetBucketPolicy",
               "s3:PutBucketPolicy", "s3:DeleteBucketPolicy", "s3:ListBucket"], arn("TestBucket")),
        allow(["ec2:AuthorizeSecurityGroupIngress", "ec2:RevokeSecurityGroupIngress"], sg_arn),
        allow(["ec2:DescribeSecurityGroups", "ec2:DescribeNetworkInterfaces", "config:GetComplianceDetailsByConfigRule",
               "cloudtrail:LookupEvents"], "*"),
        allow("lambda:InvokeFunction", arn("Response")),
        allow("logs:FilterLogEvents", log_arn),
        allow("sns:ListSubscriptionsByTopic", ref("Alerts")),
    ])
    r["TestRole"]["Properties"]["AssumeRolePolicyDocument"]["Statement"] = [{
        "Effect": "Allow", "Principal": {"AWS": sub("arn:${AWS::Partition}:iam::${AWS::AccountId}:root")},
        "Action": "sts:AssumeRole", "Condition": {"ArnEquals": {"aws:PrincipalArn": ref("TestPrincipalArn")}}}]
    outputs = {key: {"Value": value} for key, value in {
        "TestBucket": ref("TestBucket"), "AuditBucket": ref("AuditBucket"), "SecurityGroup": ref("TestSecurityGroup"),
        "VpcId": ref("LabVpc"), "ConfigRule": rule_value, "AlertTopic": ref("Alerts"),
        "Function": ref("Response"), "LogGroup": ref("ResponseLog"), "TestRoleArn": arn("TestRole"),
        "EventTable": ref("EventTable"), "TrailArn": arn("Trail"),
    }.items()}
    return {"AWSTemplateFormatVersion": "2010-09-09", "Description": "Capstone security controls monitoring and response lab",
        "Parameters": {
            "AlertEmail": {"Type": "String", "AllowedPattern": "[^@ ]+@[^@ ]+\\.[^@ ]+"},
            "TestPrincipalArn": {"Type": "String", "Description": "IAM user or IAM role ARN allowed to assume the lab test role",
                                 "AllowedPattern": "arn:aws:iam::[0-9]{12}:(user|role)/.+"},
            "CreateConfigRecorder": {"Type": "String", "Default": "true", "AllowedValues": ["true", "false"]}},
        "Conditions": {"CreateRecorder": {"Fn::Equals": [ref("CreateConfigRecorder"), "true"]},
                       "ReuseRecorder": {"Fn::Not": [{"Condition": "CreateRecorder"}]}},
        "Resources": r, "Outputs": outputs}


if __name__ == "__main__":
    target = ROOT / "infrastructure/template.json"
    target.write_text(json.dumps(build(), indent=2) + "\n")
    print(target)
