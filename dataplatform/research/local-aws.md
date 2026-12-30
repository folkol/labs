# Which AWS emulation options are actually free?

First-party documentation and source reviewed 2026-12-30. No emulator, deployment, or live AWS calls were run. “Documented” below is not a lab test result.

**Recommendation:** Test [Floci 2.7.0][floci-release] first, with one TypeScript CDK stack containing an API Gateway v2 HTTP route, a ZIP-packaged Rust Lambda, and a DynamoDB table. Floci is MIT-licensed and accountless, and has first-party evidence for each piece. The combined deployment, restart and teardown are still unverified. LocalStack Hobby is free for non-commercial use, but its documented limits rule it out for this stack with ordinary CDK assets and emulator-managed persistence. SAM/DynamoDB Local and Moto are useful test tools, not demonstrated replacements for the full CDK lifecycle.

## LocalStack: free plan, not a free fit

- **License and accounts.** The current single-image distribution requires a LocalStack account and Auth Token to activate plan entitlements; the local CDK proxy targets an emulated AWS account, not a real AWS account. Hobby is free for non-commercial use only. LocalStack documents limited offline startup with a cached valid license, not token-free installation or a genuinely air-gapped Hobby setup. The legacy Community distribution was open source (e.g. the [v4.14.0 Apache-2.0 license][ls-legacy]); the vendor says it no longer receives updates. A legacy pin is not evidence that the required features are available in a maintained free tier. [Pricing][ls-pricing] · [Auth Token][ls-auth] · [Offline FAQ][ls-faq] · [CDK guide][ls-cdk]
- **Bootstrap, deploy, destroy.** The current guide documents `lstk cdk bootstrap` and deployment of a sample; it describes `lstk cdk` as a drop-in CDK CLI proxy, so `destroy` is the corresponding local stack-delete command, not proof of clean teardown of our resources. The same guide explicitly says **CDK asset deployment (including Lambda code and S3 content) requires a paid plan**, and warns about stack updates. CloudFormation availability on Hobby does not make the usual Lambda asset workflow free. [LocalStack CDK guide][ls-cdk] · [Plan coverage][ls-coverage] · [AWS CDK destroy][cdk-destroy]
- **Compute, ingress, persistence.** Lambda, DynamoDB and API Gateway **REST v1** are listed on Hobby; the distinct API Gateway **HTTP v2** (and WebSocket API) starts at Base. REST v1 can still serve HTTP requests through Lambda proxy integration, but changing API flavors would not fix the asset or persistence gates. LocalStack documents Docker-backed Lambda; AWS documents compiling a Linux Rust binary with Cargo Lambda and deploying a `bootstrap` ZIP on `provided.al2023`. Neither establishes that the lab can deploy and invoke that asset on Hobby. LocalStack state is ephemeral by default; snapshot persistence (`PERSISTENCE=1` plus a retained volume) is listed from paid Base, not Hobby. An app-owned file or a separate local DB would be a different persistence design, not Hobby emulator persistence. [Plan coverage][ls-coverage] · [API Gateway][ls-apigw] · [Lambda][ls-lambda] · [Rust packaging][aws-rust] · [Pricing][ls-pricing] · [Persistence][ls-persist]

## Floci: best candidate for a free end-to-end stack

- **License and accounts.** MIT, without LocalStack-style commercial-use gates. The project documents no account, token or cloud credentials; the example uses the loopback emulator and dummy AWS access keys. Lambda still needs its runtime image (normally pulled from public ECR), and the default Docker executor needs Docker socket access when Floci runs in a container. Accountless does not mean first-run offline or Docker-free for this compute path. [License][floci-license] · [README][floci-readme] · [Lambda docs][floci-lambda]
- **Bootstrap, deploy, destroy.** The tagged CDK compatibility test fails its setup if `cdklocal bootstrap` or `cdklocal deploy` fails. It asserts `CREATE_COMPLETE`, exercises a CDK Docker image asset via emulated ECR and invokes the function; the fixture also declares both API Gateway flavors and a DynamoDB table with indexes. Destroy is attempted in teardown as `cdklocal destroy --force || true`: that test does **not** prove deletion succeeds or that resources are gone. Floci separately documents CloudFormation `DeleteStack`, change sets and the relevant provisioned resource types. AWS CDK bootstrap provisions shared resources such as an asset bucket, ECR repository, IAM roles and an SSM parameter; define lab teardown separately from disposal of that bootstrap stack and the emulator volume. [Compatibility test][floci-cdk-test] · [CDK fixture][floci-cdk-stack] · [CloudFormation][floci-cfn] · [CDK bootstrap][cdk-bootstrap] · [CDK destroy][cdk-destroy]
- **Rust and ingress.** Floci documents execution of ZIP-based `provided.*` runtimes through the package's `bootstrap`, with AWS Lambda base images. That is a direct match to AWS's Rust packaging contract, not evidence that Floci's CDK fixture tested a Rust ZIP. Floci also documents the v2 HTTP data plane and local `execute-api` endpoints, and REST v1 Lambda proxy as another option. The CDK fixture's v2 HTTP route uses an HTTP backend, not a Rust Lambda. Verify the Rust ZIP/S3 asset path, CPU architecture, API Gateway-to-Lambda request/response, and local endpoint routing from both the host and the function container rather than inferring them from those separate examples. [Floci Lambda][floci-lambda] · [Floci API Gateway][floci-apigw] · [CDK fixture][floci-cdk-stack] · [AWS Rust packaging][aws-rust]
- **Persistence.** Floci defaults to memory; set `FLOCI_STORAGE_MODE=persistent` and mount the configured data directory (`FLOCI_STORAGE_PERSISTENT_PATH`, e.g. `/app/data`). Its docs describe immediate disk writes and per-service overrides, including DynamoDB, S3 and Lambda; the tagged source also uses storage backends for CloudFormation stacks and API Gateway v2 routes, stages and integrations. These are reasons to try restart recovery, not proof that the stack, invoke URL and data all survive together on the lab host. [Storage configuration][floci-storage] · [CloudFormation storage source][floci-cfn-store] · [API Gateway v2 storage source][floci-api-store]

## Free alternatives for narrower tests

- **Moto** (Apache-2.0): `moto_server` exposes mocks locally with dummy credentials, usable outside Python. Its documented CloudFormation operation list includes change sets and stack deletion, but that is not a demonstrated modern CDK bootstrap, asset publication and teardown workflow. There is real Docker-backed Lambda execution and a separate simple stub; the docs do not establish this Rust `provided.al2023` path. Gateway control-plane coverage is partial (e.g. REST `test_invoke_method` is unimplemented and some v2 route/integration parameters are missing); don't infer client-facing Lambda proxy ingress from API creation. Treat state as process-local: server-mode docs describe sharing/resetting in-process backends, not durable restart recovery. Useful for isolated AWS client tests, not the lab runtime. [License][moto-license] · [Server mode][moto-server] · [Dummy credentials][moto-creds] · [CloudFormation][moto-cfn] · [Lambda][moto-lambda] · [REST API][moto-v1] · [HTTP API][moto-v2]
- **AWS SAM CLI + DynamoDB Local:** SAM CLI is Apache-2.0; DynamoDB Local is a separate AWS download offered at no charge and accepts dummy SDK credentials. On the local-only path, build for `provided.al2023` with Cargo Lambda, `cdk synth`, then use `sam local start-api` for Docker-backed Lambda HTTP testing from the synthesized template. AWS documents local proxy testing, not all API Gateway behavior. DynamoDB Local can write to a mounted directory using `-dbPath` (not `-inMemory`). This gives a Rust/HTTP/data development loop without a live AWS account, but does not emulate CloudFormation or bootstrap, deploy or destroy one real CDK stack locally; the database process and its lifecycle are separate. Do not use `sam deploy` as part of this local fallback. [SAM CLI license][sam-license] · [CDK local testing][sam-cdk] · [SAM Rust build][sam-rust] · [Local HTTP][sam-api] · [DynamoDB download][ddb-local] · [DynamoDB options][ddb-options]

## Proposed acceptance check (not executed)

Pin emulator, CDK CLI/library and endpoint wrapper versions. Use only dummy AWS credentials and explicit emulator endpoints, including the Lambda's DynamoDB client; keep real profiles out and prevent traffic to live AWS service endpoints. On a fresh volume, bootstrap and deploy the minimal stack; require CloudFormation success and confirm that the Rust ZIP was published to local S3. Call the HTTP route with a real client and verify a DynamoDB write and read through it. Restart Floci with the same volume and require the same route and data to work without redeploying. Then require `cdklocal destroy` to exit successfully and independently confirm that the application stack, API, function and non-retained table are gone. Confirm fresh re-deployability; track the shared bootstrap and emulator volume separately. If Floci fails these checks, use SAM/Moto only for partial verification and discuss real AWS before incurring any cost.

[floci-release]: https://github.com/floci-io/floci/releases/tag/2.7.0
[floci-license]: https://github.com/floci-io/floci/blob/2.7.0/LICENSE
[floci-readme]: https://github.com/floci-io/floci/blob/2.7.0/README.md
[floci-cdk-test]: https://github.com/floci-io/floci/blob/2.7.0/compatibility-tests/compat-cdk/test/cdk.bats
[floci-cdk-stack]: https://github.com/floci-io/floci/blob/2.7.0/compatibility-tests/compat-cdk/lib/floci-stack.ts
[floci-cfn]: https://github.com/floci-io/floci/blob/2.7.0/docs/services/cloudformation.md
[floci-lambda]: https://github.com/floci-io/floci/blob/2.7.0/docs/services/lambda.md
[floci-apigw]: https://github.com/floci-io/floci/blob/2.7.0/docs/services/api-gateway.md
[floci-storage]: https://github.com/floci-io/floci/blob/2.7.0/docs/configuration/storage.md
[floci-cfn-store]: https://github.com/floci-io/floci/blob/2.7.0/src/main/java/io/floci/aws/services/cloudformation/CloudFormationService.java#L198-L269
[floci-api-store]: https://github.com/floci-io/floci/blob/2.7.0/src/main/java/io/floci/aws/services/apigatewayv2/ApiGatewayV2Service.java#L42-L79
[ls-pricing]: https://localstack.cloud/pricing
[ls-coverage]: https://docs.localstack.cloud/aws/licensing/
[ls-auth]: https://docs.localstack.cloud/aws/getting-started/auth-token/
[ls-faq]: https://docs.localstack.cloud/aws/getting-started/faq/#how-does-localstack-cache-its-license-for-offline-or-intermittent-connectivity
[ls-legacy]: https://github.com/localstack/localstack/blob/v4.14.0/LICENSE.txt
[ls-cdk]: https://docs.localstack.cloud/aws/connecting/infrastructure-as-code/aws-cdk/
[ls-lambda]: https://docs.localstack.cloud/aws/services/lambda/
[ls-apigw]: https://docs.localstack.cloud/aws/services/apigateway/
[ls-persist]: https://docs.localstack.cloud/aws/developer-tools/snapshots/persistence/
[cdk-bootstrap]: https://docs.aws.amazon.com/cdk/v2/guide/bootstrapping-env.html
[cdk-destroy]: https://docs.aws.amazon.com/cdk/v2/guide/ref-cli-cmd-destroy.html
[aws-rust]: https://docs.aws.amazon.com/lambda/latest/dg/rust-package.html
[moto-license]: https://github.com/getmoto/moto/blob/master/LICENSE
[moto-server]: https://docs.getmoto.org/en/latest/docs/server_mode.html
[moto-creds]: https://docs.getmoto.org/en/latest/docs/getting_started.html
[moto-cfn]: https://docs.getmoto.org/en/latest/docs/services/cloudformation.html
[moto-lambda]: https://docs.getmoto.org/en/latest/docs/services/lambda.html
[moto-v1]: https://docs.getmoto.org/en/latest/docs/services/apigateway.html
[moto-v2]: https://docs.getmoto.org/en/latest/docs/services/apigatewayv2.html
[sam-license]: https://github.com/aws/aws-sam-cli/blob/develop/LICENSE
[sam-cdk]: https://docs.aws.amazon.com/cdk/v2/guide/testing-locally-with-sam-cli.html
[sam-rust]: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/building-rust.html
[sam-api]: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-sam-cli-using-start-api.html
[ddb-local]: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html
[ddb-options]: https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.UsageNotes.html
