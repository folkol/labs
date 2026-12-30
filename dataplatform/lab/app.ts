import { App, CfnOutput, Stack } from 'aws-cdk-lib';
import { HttpApi, HttpMethod } from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import { Code, Function, Runtime } from 'aws-cdk-lib/aws-lambda';
import { join } from 'node:path';

const app = new App();
const stack = new Stack(app, 'MarketingLab', { env: { account: '000000000000', region: 'us-east-1' } });
const handler = new Function(stack, 'GoogleAds', {
  runtime: Runtime.PROVIDED_AL2023,
  handler: 'bootstrap',
  code: Code.fromAsset(join(__dirname, 'bootstrap.zip')),
});
const api = new HttpApi(stack, 'Api');
const integration = new HttpLambdaIntegration('GoogleAdsIntegration', handler);
api.addRoutes({ path: '/v26/customers:listAccessibleCustomers', methods: [HttpMethod.GET], integration });
api.addRoutes({ path: '/v26/customers/{customerId}/googleAds:search', methods: [HttpMethod.POST], integration });
new CfnOutput(stack, 'ApiId', { value: api.apiId });
