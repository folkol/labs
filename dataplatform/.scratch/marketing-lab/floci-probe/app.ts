import { App, CfnOutput, RemovalPolicy, Stack } from 'aws-cdk-lib';
import { HttpApi, HttpMethod } from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import { AttributeType, BillingMode, Table } from 'aws-cdk-lib/aws-dynamodb';
import { Code, Function, Runtime } from 'aws-cdk-lib/aws-lambda';
import { join } from 'node:path';

const app = new App();
const stack = new Stack(app, 'DataplatformFlociProbe', { env: { account: '000000000000', region: 'us-east-1' }});
const table = new Table(stack, 'Records', {
  tableName: 'floci-probe-records', partitionKey: { name: 'id', type: AttributeType.STRING },
  billingMode: BillingMode.PAY_PER_REQUEST, removalPolicy: RemovalPolicy.DESTROY,
});
const handler = new Function(stack, 'Handler', {
  runtime: Runtime.PROVIDED_AL2023, handler: 'bootstrap', code: Code.fromAsset(join(__dirname, 'bootstrap.zip')),
  environment: { PROBE_DYNAMODB: 'http://host.docker.internal:14566' },
});
table.grantReadWriteData(handler);
const api = new HttpApi(stack, 'Api');
api.addRoutes({ path: '/probe', methods: [HttpMethod.POST], integration: new HttpLambdaIntegration('Integration', handler) });
new CfnOutput(stack, 'ApiId', { value: api.apiId });
