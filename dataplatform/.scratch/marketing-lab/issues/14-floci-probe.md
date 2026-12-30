# Can Floci deploy, restart and destroy the minimal Rust stack?

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 09

## Question

Verify the [local runtime decision](09-runtime.md) on the lab host with pinned Floci tooling and a minimal TypeScript CDK app. Use a single application stack with API Gateway HTTP API v2, a ZIP-packaged Rust Lambda, and DynamoDB.

## Checks

- From a fresh local emulator, bootstrap and deploy with one command. Confirm that CDK publishes the Rust asset locally and the stack completes.
- Call the HTTP route to write and read a DynamoDB record. Restart the emulator using the same volume; verify that the same route reads the record without a redeploy.
- Run one teardown command. Independently verify the application stack, API, function and table are gone, and that redeploy starts with no lab data. Local bootstrap resources can remain.
- Record versions, commands, observed results and the first failing step if any. Do not select a fallback or deploy to real AWS as part of this test.

## Comments

- Startup preflight passed. Docker Desktop's Linux engine reported `29.10.2`. Pulled `floci/floci:2.7.0`, ran it on loopback port `14566` without an account or token, and got `UP` from `/_floci/health`. Stopped the temporary container. This did not test CDK, Rust invocation, persistent storage, or stack teardown.

## Answer

- The [minimal probe](../floci-probe/README.md) passed on Docker Desktop 29.10.2 with Floci 2.7.0, Node 24.15.0, CDK CLI 2.1153.0, CDK library 2.280.1, `cdklocal` 3.1.0, and a Rust 1.88 Alpine build container. Fresh `bash local.sh deploy` bootstrapped the emulator, published the Rust ZIP to local S3, and deployed the stack. `bash local.sh destroy` removed the application stack.
- An HTTP POST through API Gateway invoked the Rust Lambda and atomically incremented a DynamoDB counter to `1`. Restarting Floci with the same volume and waiting for readiness gave `2` from the same route, without redeploying. A call immediately after restart returned an empty reply before readiness.
- After destroy, direct queries confirmed the HTTP API, function, and table were missing, and only the bootstrap stack remained active. Redeploying and calling the route returned `1` again. Removed the dedicated probe container and volume after testing.
- `cdklocal` is deprecated and required an explicit S3 endpoint alongside the general endpoint. Floci warned that it did not apply the IAM policy document: the probe demonstrates the local data path, not IAM enforcement. No live AWS resources were used.
