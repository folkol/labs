import { App, CfnOutput, Stack } from 'aws-cdk-lib';
import { HttpApi, HttpMethod } from 'aws-cdk-lib/aws-apigatewayv2';
import { HttpLambdaIntegration } from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import { Code, Function, Runtime } from 'aws-cdk-lib/aws-lambda';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const app = new App();
const stack = new Stack(app, 'MarketingLab', { env: { account: '000000000000', region: 'us-east-1' } });
const profiles = JSON.parse(readFileSync(join(__dirname, 'profiles.json'), 'utf8'));
const integer = (value: unknown, min: number, max: number): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value >= min && value <= max;
const codes = (value: unknown, code: RegExp): boolean =>
  Array.isArray(value) && value.length > 0 && value.length <= 20 && value.every(item => typeof item === 'string' && code.test(item));
if (!Array.isArray(profiles) || profiles.length < 1 || profiles.length > 10 || profiles.some((profile) =>
  !profile || typeof profile !== 'object' || !integer(profile.id, 0, 999) ||
  typeof profile.name !== 'string' || profile.name.length === 0 || profile.name.length > 80 || !integer(profile.journeys, 1, 10_000_000) ||
  !integer(profile.accounts, 1, 10_000) || !integer(profile.sensitivity, 0, 80) ||
  !codes(profile.markets, /^[A-Z]{2}$/) || !codes(profile.currencies, /^[A-Z]{3}$/) || typeof profile.ga4 !== 'boolean' ||
  Object.entries(profile.providerAccounts ?? {}).some(([provider, count]) => !['google', 'meta', 'microsoft'].includes(provider) || !integer(count, 0, 10_000))) ||
  new Set(profiles.map(profile => profile.id)).size !== profiles.length) {
  throw new Error('Invalid advertiser profiles. See profiles.json.');
}
const seed = process.env.LAB_SEED ?? app.node.tryGetContext('seed') ?? '42';
if (!/^\d{1,15}$/.test(String(seed))) throw new Error('The seed must be a nonnegative integer of up to 15 digits.');
const handler = new Function(stack, 'ProviderMocks', {
  runtime: Runtime.PROVIDED_AL2023,
  handler: 'bootstrap',
  code: Code.fromAsset(join(__dirname, 'bootstrap.zip')),
  environment: { LAB_PROFILES: JSON.stringify(profiles), LAB_SEED: String(seed) },
});
const api = new HttpApi(stack, 'Api');
const integration = new HttpLambdaIntegration('ProviderMockIntegration', handler);
const routes = (method: HttpMethod, paths: string[]) => {
  for (const path of paths) api.addRoutes({ path, methods: [method], integration });
};
routes(HttpMethod.GET, [
  '/v26/customers:listAccessibleCustomers', '/v27.0/me/adaccounts', '/v27.0/{account}', '/v27.0/{account}/{edge}',
  '/v1beta/accountSummaries', '/v1beta/properties/{property}/metadata', '/report-downloads/{ticket}',
]);
routes(HttpMethod.POST, [
  '/v26/customers/{customerId}/googleAds:search', '/v1beta/properties/{operation}',
  '/CustomerManagement/v13/User/Query', '/CustomerManagement/v13/Accounts/Search',
  '/CampaignManagement/v13/Campaigns/QueryByAccountId', '/CampaignManagement/v13/AdGroups/QueryByCampaignId',
  '/CampaignManagement/v13/Ads/QueryByAdGroupId', '/Reporting/v13/GenerateReport/Submit', '/Reporting/v13/GenerateReport/Poll',
]);
new CfnOutput(stack, 'ApiId', { value: api.apiId });
