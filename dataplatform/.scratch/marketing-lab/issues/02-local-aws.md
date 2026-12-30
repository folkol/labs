# Which AWS emulation options are actually free?

Type: research
Label: wayfinder:research
Status: resolved
Assignee: Matte

## Question

Check current first-party licensing, account requirements and practical support for CDK bootstrap, deploy and destroy, Rust compute, HTTP ingress and persistence. Compare LocalStack with viable free alternatives. Distinguish documented support from unverified assumptions.

## Answer

Try Floci first: it is MIT-licensed and accountless, with documented CDK, Rust Lambda, HTTP ingress and persistence support. Verify the combined Rust ZIP deployment, restart recovery and teardown locally. LocalStack Hobby requires an account/token and lacks CDK asset deployment, API Gateway HTTP v2 and emulator persistence; SAM/DynamoDB Local and Moto cover narrower tests.

Research: `75d150679a8481429b5e3c3c8850f535fd3cc180:dataplatform/research/local-aws.md`
