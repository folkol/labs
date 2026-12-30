# Which local deployment can stand in for AWS?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 02, 08

## Question

Choose the free local target and AWS service set, including one-command teardown of persisted data and safeguards against accidental cloud deployment. If no free target works, what needs approval?

## Answer

- Try Floci first. The [runtime research](02-local-aws.md) found that Floci is MIT-licensed and accountless, while the current LocalStack Hobby distribution requires a LocalStack account and Auth Token (not an AWS account). Hobby documents API Gateway REST v1, but not HTTP API v2, CDK asset publication or managed persistence on the free tier. The legacy Community distribution is distinct from current Hobby.
- Start with one TypeScript CDK app and one application stack. Require one command to deploy everything and one command to destroy the application stack and its data. Stop/restart preserves data; destroy may leave the emulator and local CDK bootstrap in place. No separate volume-wipe workflow for now.
- Use ordinary explicit emulator endpoints and dummy local credentials for CDK and the Rust runtime. Do not add a bespoke deployment guard. Do not deploy to real AWS or incur AWS costs without approval.
- [Verify the minimal stack on Floci](14-floci-probe.md): API Gateway HTTP API v2, a ZIP-packaged Rust Lambda, and DynamoDB, including restart recovery and teardown. This is the first target to try, not a claim that the combined stack works. Defer the fallback decision until there is test evidence.
