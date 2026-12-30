import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const outputs = JSON.parse(await readFile(new URL('./outputs.json', import.meta.url), 'utf8'));
const origin = process.env.GOOGLE_ADS_ORIGIN ?? `http://${outputs.MarketingLab.ApiId}.execute-api.localhost.localstack.cloud:14566`;
const headers = { authorization: 'Bearer local-google-ads', 'content-type': 'application/json' };
async function request(path, body) {
  const res = await fetch(origin + '/v26/' + path, { headers, ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}), signal: AbortSignal.timeout(25000) });
  const text = await res.text();
  assert.equal(res.status, 200, text);
  return JSON.parse(text);
}
const { resourceNames: [customer] } = await request('customers:listAccessibleCustomers');
assert.match(customer, /^customers\/\d+$/);
const daysAgo = (days) => new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10);
const start = process.env.START_DATE ?? daysAgo(5);
const end = process.env.END_DATE ?? daysAgo(3);
const query = `SELECT campaign.resource_name, segments.date, metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.conversions, metrics.conversions_value FROM campaign WHERE segments.date BETWEEN '${start}' AND '${end}' ORDER BY segments.date, campaign.resource_name`;
const path = `${customer}/googleAds:search`;
const first = await request(path, { query });
assert.equal(first.results.length, 2);
assert.ok(first.nextPageToken);
const last = await request(path, { query, pageToken: first.nextPageToken });
assert.equal(last.results.length, 1);
assert.equal(last.nextPageToken, undefined);
assert.deepEqual(await request(path, { query }), first);
const rows = [...first.results, ...last.results];
assert.equal(rows[0].segments.date, start);
assert.equal(rows.at(-1).segments.date, end);
for (const row of rows) {
  assert.ok(row.campaign.resourceName.startsWith(`${customer}/campaigns/`));
  for (const field of ['costMicros', 'impressions', 'clicks']) assert.match(row.metrics[field], /^\d+$/);
  for (const field of ['conversions', 'conversionsValue']) assert.equal(typeof row.metrics[field], 'number');
}
console.log(JSON.stringify({ customer, rows }));
