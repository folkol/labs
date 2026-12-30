import assert from 'node:assert/strict';
import { call, daysAgo, googleQuery, msHeaders, poll, searchAccounts, storedCsv, submit } from './http.mjs';

const start = process.env.START_DATE ?? daysAgo(5);
const end = process.env.END_DATE ?? daysAgo(3);
const google = (customer, query, pageToken) => call('google', `/v26/${customer}/googleAds:search`, { query, ...(pageToken && { pageToken }) });
const { resourceNames: [customer, manager] } = await call('google', '/v26/customers:listAccessibleCustomers');
assert.match(customer, /^customers\/\d+$/);
const hierarchy = 'SELECT customer_client.client_customer, customer_client.level, customer_client.manager FROM customer_client WHERE customer_client.level <= 1';
const roots = await google(manager, hierarchy);
assert.equal(roots.results[0].customerClient.manager, true);
assert.equal(roots.results[1].customerClient.level, '1');
assert.ok((await google(manager, hierarchy, roots.nextPageToken)).results.length > 0);
for (const [resource, field] of [['customer', 'customer'], ['campaign', 'campaign'], ['ad_group', 'adGroup'], ['ad_group_ad', 'adGroupAd']]) {
  const metadata = await google(customer, `SELECT ${resource}.resource_name FROM ${resource}`);
  assert.ok(metadata.results[0][field].resourceName.startsWith(customer));
  const query = googleQuery(resource, start, end);
  const page = await google(customer, query);
  assert.equal(page.results.length, 2);
  assert.ok(page.nextPageToken);
  assert.ok((await google(customer, query, page.nextPageToken)).results.length > 0);
  assert.deepEqual(await google(customer, query), page);
  for (const { metrics } of page.results) {
    for (const key of ['costMicros', 'impressions', 'clicks']) assert.match(metrics[key], /^\d+$/);
    for (const key of ['conversions', 'conversionsValue']) assert.equal(typeof metrics[key], 'number');
  }
}
console.log('Google Ads: roots, manager traversal, four metadata and daily report grains');

const metaAccounts = await call('meta', '/v27.0/me/adaccounts');
const metaAccount = metaAccounts.data[0].id;
assert.equal((await call('meta', metaAccounts.paging.next)).data.length, 2);
for (const edge of ['campaigns', 'adsets', 'ads']) assert.equal((await call('meta', `/v27.0/${metaAccount}/${edge}`)).data.length, 2);
for (const level of ['account', 'campaign', 'adset', 'ad']) {
  const p = new URLSearchParams({ level, time_increment: '1', time_range: JSON.stringify({ since: start, until: end }), fields: 'account_id,campaign_id,adset_id,ad_id,date_start,date_stop,account_currency,spend,impressions,clicks,actions,action_values' });
  const page = await call('meta', `/v27.0/${metaAccount}/insights?${p}`);
  assert.equal(page.data.length, 2);
  assert.ok((await call('meta', page.paging.next)).data.length > 0);
  assert.match(page.data[0].spend, /^\d+\.\d\d$/);
  for (const row of page.data) if (row.actions) assert.equal(row.actions[0].action_type, row.action_values[0].action_type);
}
console.log('Meta: cursor-paged discovery and four synchronous daily Insights grains');

const { User } = await call('ms', '/CustomerManagement/v13/User/Query', {});
assert.equal(User.Id, '1');
const { Accounts: [msAccount] } = await searchAccounts(0, 2);
assert.equal((await searchAccounts(1, 2)).Accounts.length, 2);
const callMs = (path, body) => call('ms', `/CampaignManagement/v13/${path}`, body, msHeaders(msAccount));
const { Campaigns: [campaign] } = await callMs('Campaigns/QueryByAccountId', { AccountId: msAccount.Id, CampaignType: 'Search' });
const { AdGroups: [group] } = await callMs('AdGroups/QueryByCampaignId', { CampaignId: campaign.Id });
const { Ads: [ad] } = await callMs('Ads/QueryByAdGroupId', { AdGroupId: group.Id, AdTypes: ['ResponsiveSearch'] });
assert.equal(ad.Type, 'ResponsiveSearch');
for (const grain of ['Account', 'Campaign', 'AdGroup', 'Ad']) {
  const { ReportRequestId: id } = await submit(msAccount, grain, start, end);
  assert.equal((await poll(msAccount, id)).ReportRequestStatus.Status, 'Pending');
  const { ReportRequestStatus: job } = await poll(msAccount, id);
  assert.equal(job.Status, 'Success');
  const csv = storedCsv(await call(null, job.ReportDownloadUrl));
  assert.match(csv, /TimePeriod,AccountId,/);
  assert.match(csv, /ConversionsQualified,Revenue/);
  assert.ok(csv.split('\r\n').length > 2);
}
console.log('Microsoft: account and ad discovery, pending/success polling, four downloadable ZIP/CSV reports');

const gaPage = await call('ga', '/v1beta/accountSummaries?pageSize=1');
assert.ok(gaPage.nextPageToken);
assert.equal((await call('ga', `/v1beta/accountSummaries?pageSize=1&pageToken=${gaPage.nextPageToken}`)).accountSummaries.length, 1);
const resource = gaPage.accountSummaries[0].propertySummaries[0].property;
const ga = (action, opts) => call('ga', `/v1beta/${resource}:${action}`, opts);
assert.ok((await call('ga', `/v1beta/${resource}/metadata`)).metrics.some(m => m.apiName === 'purchaseRevenue'));
for (const [dimensions, metrics] of [
  [['date', 'sessionSourceMedium', 'sessionCampaignId'], ['sessions']],
  [['date', 'source', 'campaignId'], ['keyEvents', 'purchaseRevenue']],
  [['date'], ['ecommercePurchases', 'grossPurchaseRevenue', 'purchaseRevenue', 'refundAmount']],
  [['date', 'itemId'], ['itemsPurchased', 'itemRevenue']],
]) {
  const fields = { dimensions: dimensions.map(name => ({ name })), metrics: metrics.map(name => ({ name })) };
  const check = await ga('checkCompatibility', { ...fields, compatibilityFilter: 'COMPATIBLE' });
  assert.ok(metrics.every(name => check.metricCompatibilities.some(m => m.metricMetadata.apiName === name)));
  const report = { ...fields, dateRanges: [{ startDate: start, endDate: end }], limit: '1' };
  const first = await ga('runReport', report);
  const second = await ga('runReport', { ...report, offset: '1' });
  assert.equal(first.rows.length, 1);
  assert.ok(first.rowCount >= 2);
  assert.notDeepEqual(first.rows[0].dimensionValues, second.rows[0].dimensionValues);
  assert.equal(typeof first.rows[0].metricValues[0].value, 'string');
}
assert.deepEqual([metaAccounts.data[0].name, msAccount.Name, gaPage.accountSummaries[0].displayName].map(name => name.split(' — ')[0]), ['Corner shop', 'Corner shop', 'Corner shop']);
assert.ok((await google(customer, 'SELECT customer.descriptive_name FROM customer')).results[0].customer.descriptiveName.startsWith('Corner shop'));
console.log('GA4: property discovery, compatibility, offset-paged acquisition, attribution, ecommerce and item reports');