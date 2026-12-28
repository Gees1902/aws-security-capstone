# Package validation

## Checks completed during preparation

- Eleven offline unit tests passed using fake AWS clients. They cover restoration, compliant changes, event replay, notification retry after successful correction, failed correction, out-of-scope events, self-generated events, failed API events, public SSH detection, and stale Config events.
- Python source files compiled successfully.
- The generated CloudFormation JSON passed cfn-lint schema and dependency checks in both conditional recorder modes.
- The local command interface loaded successfully with boto3 installed.
- The standalone SVG architecture diagram was rendered and visually inspected.

## Live validation pending

The package has not been deployed into the user's AWS account. Account permissions, CloudFormation provisioning, Config recording and evaluation, actual EventBridge event matching, notification delivery, service latency, costs, and screenshots still require the live test sequence. Unit tests and schema checks establish local behavior and template structure. Populate the validation report using actual AWS observations.
