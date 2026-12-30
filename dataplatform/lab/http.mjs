import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

let configured = process.env.LAB_ORIGIN ?? process.env.GOOGLE_ADS_ORIGIN;
if (!configured) {
  const outputs = JSON.parse(await readFile(new URL('./outputs.json', import.meta.url), 'utf8'));
  configured = `http://${outputs.MarketingLab.ApiId}.execute-api.localhost.localstack.cloud:14566`;
}
export const origin = configured;
const tokens = { google: 'local-google-ads', meta: 'local-meta', ms: 'local-microsoft', ga: 'local-ga4' };
export const daysAgo = (days) => new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10);
export function dateParts(date) {
  const [Year, Month, Day] = date.split('-').map(Number);
  return { Year, Month, Day };
}
export async function call(provider, path, body, extraHeaders) {
  const headers = { 'content-type': 'application/json', ...extraHeaders };
  if (provider) headers.authorization = `Bearer ${tokens[provider]}`;
  if (provider === 'ms') headers.DeveloperToken = 'local-developer-token';
  const url = new URL(path, origin);
  assert.equal(url.origin, new URL(origin).origin, 'refusing to call a non-lab URL');
  const response = await fetch(url, { headers, ...(body !== undefined ? { method: 'POST', body: JSON.stringify(body) } : {}), signal: AbortSignal.timeout(25000) });
  const bytes = Buffer.from(await response.arrayBuffer());
  assert.equal(response.status, 200, bytes.toString());
  return response.headers.get('content-type')?.startsWith('application/zip') ? bytes : JSON.parse(bytes.toString());
}
export function storedCsv(bytes) {
  assert.equal(bytes.readUInt32LE(0), 0x04034b50, 'ZIP local header');
  assert.equal(bytes.readUInt16LE(8), 0, 'stored ZIP entry');
  const size = bytes.readUInt32LE(18);
  const offset = 30 + bytes.readUInt16LE(26) + bytes.readUInt16LE(28);
  assert.ok(size > 0);
  return bytes.toString('utf8', offset, offset + size);
}
export function googleQuery(resource, start, end) {
  return `SELECT ${resource}.resource_name, segments.date, metrics.cost_micros, metrics.impressions, metrics.clicks, metrics.conversions, metrics.conversions_value FROM ${resource} WHERE segments.date BETWEEN '${start}' AND '${end}' ORDER BY segments.date, ${resource}.resource_name`;
}
export const searchAccounts = (Index, Size) => call('ms', '/CustomerManagement/v13/Accounts/Search', { Predicates: [{ Field: 'UserId', Operator: 'Equals', Value: '1' }], PageInfo: { Index, Size } });
export const msHeaders = (account) => ({ CustomerId: account.ParentCustomerId, CustomerAccountId: account.Id });
export function submit(account, grain, start, end) {
  const fields = ['Account', 'Campaign', 'AdGroup', 'Ad'];
  return call('ms', '/Reporting/v13/GenerateReport/Submit', { ReportRequest: {
    Type: `${grain}PerformanceReportRequest`, Aggregation: 'Daily', Format: 'Csv', FormatVersion: '2.0',
    ExcludeReportHeader: true, ExcludeReportFooter: true,
    Scope: { AccountIds: [account.Id] }, Time: { CustomDateRangeStart: dateParts(start), CustomDateRangeEnd: dateParts(end), ReportTimeZone: 'CoordinatedUniversalTime' },
    Columns: ['TimePeriod', ...fields.slice(0, fields.indexOf(grain) + 1).map(field => `${field}Id`), 'CurrencyCode', 'Spend', 'Impressions', 'Clicks', 'ConversionsQualified', 'Revenue'],
  } }, msHeaders(account));
}
export const poll = (account, id) => call('ms', '/Reporting/v13/GenerateReport/Poll', { ReportRequestId: id }, msHeaders(account));