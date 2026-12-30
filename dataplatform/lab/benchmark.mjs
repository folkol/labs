import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';
import { call, daysAgo, googleQuery, poll, searchAccounts, storedCsv, submit } from './http.mjs';

const samples = Number(process.env.BENCH_SAMPLES ?? 10);
assert.ok(Number.isInteger(samples) && samples > 0 && samples <= 25);
const end = daysAgo(1);
const start = daysAgo(90);
async function measure(name, fn) {
  const times = [];
  let result;
  for (let i = 0; i < samples; i++) {
    const begin = performance.now();
    const sample = await fn(i);
    times.push(performance.now() - begin);
    if (i === 0) result = sample;
  }
  times.sort((a, b) => a - b);
  const p = n => Number(times[Math.ceil(n * times.length) - 1].toFixed(1));
  console.log(JSON.stringify({ workload: name, samples, p50Ms: p(.5), p95Ms: p(.95), minMs: p(.01), ...result }));
}
const inventory = [...(await searchAccounts(0, 1000)).Accounts, ...(await searchAccounts(1, 1000)).Accounts];
const enterprise = inventory.filter(a => a.Name.startsWith('Global enterprise'));
assert.equal(enterprise.length, 1200);
const account = enterprise[0];
const { resourceNames } = await call('google', '/v26/customers:listAccessibleCustomers');
const manager = resourceNames.at(-1);
const { results } = await call('google', `/v26/${manager}/googleAds:search`, { query: 'SELECT customer_client.client_customer FROM customer_client WHERE customer_client.level = 1' });
const customer = results[0].customerClient.clientCustomer;
const property = '/v1beta/properties/7000000003:runReport';
const query = googleQuery('ad_group_ad', start, end);
const first = await call('google', `/v26/${customer}/googleAds:search`, { query });
const token = first.nextPageToken;
assert.ok(token);
console.log(JSON.stringify({ enterpriseAccounts: enterprise.length, configuredJourneysPerDay: 1_000_000, from: start, to: end }));
await measure('Google v26, one ad report page (90-day window)', async () => {
  const page = await call('google', `/v26/${customer}/googleAds:search`, { query });
  return { rows: page.results.length };
});
await measure('Google v26, ten continuation pages', async () => {
  let next = token, rows = 0;
  for (let i = 0; i < 10; i++) {
    assert.ok(next);
    const page = await call('google', `/v26/${customer}/googleAds:search`, { query, pageToken: next });
    rows += page.results.length;
    next = page.nextPageToken;
  }
  return { rows };
});
await measure('Microsoft, 90-day daily ad report, submit + 2 polls + ZIP', async () => {
  const { ReportRequestId: id } = await submit(account, 'Ad', start, end);
  assert.equal((await poll(account, id)).ReportRequestStatus.Status, 'Pending');
  const { ReportRequestStatus: status } = await poll(account, id);
  assert.equal(status.Status, 'Success');
  const zip = await call(null, status.ReportDownloadUrl);
  return { rows: storedCsv(zip).trimEnd().split('\r\n').length - 1, bytes: zip.length };
});
const metaAccount = '/v27.0/act_1100200001/insights?' + new URLSearchParams({ level: 'ad', time_increment: '1', time_range: JSON.stringify({ since: start, until: end }) });
await measure('Meta, first and next ad Insights page (90-day window)', async () => {
  const first = await call('meta', metaAccount);
  assert.ok(first.paging.next);
  const page = await call('meta', first.paging.next);
  return { rows: first.data.length + page.data.length };
});
await measure('GA4 enterprise property, 90 days of source/medium acquisition', async () => {
  const report = await call('ga', property, { dateRanges: [{ startDate: start, endDate: end }], dimensions: ['date', 'sessionSourceMedium'].map(name => ({ name })), metrics: [{ name: 'sessions' }], limit: '1000' });
  assert.equal(report.rows.length, report.rowCount);
  return { rows: report.rowCount, bytes: Buffer.byteLength(JSON.stringify(report)) };
});