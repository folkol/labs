# Google Ads analytical reads — API v26

Verified against public first-party documentation on 2026-12-30; no authenticated requests were made. **Recommendation:** implement REST v26 `ListAccessibleCustomers` and paged GAQL `Search` first. Use the same wire contract locally and against Google. Add `SearchStream` only if a bulk-read consumer needs it; no report-job polling is required.

## Endpoint and credentials

- Pin the major version in the client: production origin `https://googleads.googleapis.com`, path prefix `/v26`. v26 is active; the release notes list v26.3 (2026-12-09), and Google's schedule lists November 2027 for the v26 sunset. Minor versions roll into the same endpoint; `/v26.3` is not a version you can request. Keep origin separate from version. Google also exposes gRPC, which is a different transport, not a path rewrite. Its Python client documents `endpoint` / `GOOGLE_ADS_ENDPOINT`; that does not make an SDK configured for gRPC work against a REST-only emulator. Rust is not listed among Google's Ads client libraries, so use HTTP/JSON for this Rust-facing contract. [Release notes][release] · [Sunset schedule][sunset] · [Versioning][version] · [Google client libraries][libs] · [Python configuration][py] · [REST requests][rest]
- Live requests send `Authorization: Bearer <OAuth access token>` from an enabled Google Cloud project, with scope `https://www.googleapis.com/auth/adwords`. Use user OAuth with refreshable credentials or a service account explicitly granted access in Google Ads (directly or through a manager). Google documents an approximately one-hour access token lifetime. When accessing a client through a manager, send `login-customer-id: <manager ID>` without hyphens; the *target* advertiser ID remains in the URL. For direct access, omit the manager header. [Cloud project][cloud] · [OAuth overview][oauth] · [Service accounts][sa] · [Call structure][headers]
- **Do not require `developer-token` on the v26 wire.** Google's dated migration notice says developer tokens were sunset on 2026-09-09; the header is now optional and ignored, and API access is determined by the project that owns the OAuth client or service account. Some general REST/quickstart documentation still says the header is required; follow the migration notice for v26. Apply or upgrade in Google Cloud Console, not a manager account's legacy API Center. A Test-only project calling a production account can return `AuthorizationError.CLOUD_PROJECT_NOT_APPROVED_FOR_PRODUCTION`; a valid access token alone does not grant account access or production access. [Migration notice][token] · [Older REST guidance][restauth] · [Access levels][access]

## Discover accounts and read metadata

1. `GET /v26/customers:listAccessibleCustomers` (no body or target customer ID). Response: `{"resourceNames":["customers/1234567890", ...]}`. It lists accounts directly accessible to the OAuth identity, not all descendants; `login-customer-id` has no effect on this call. [List accessible customers][list]
2. For managers, run `Search` on the manager with `SELECT customer_client.client_customer, customer_client.id, customer_client.level, customer_client.manager, customer_client.status, customer_client.descriptive_name, customer_client.currency_code, customer_client.time_zone FROM customer_client WHERE customer_client.level <= 1`. Level 0 is self; level 1 is direct children. Recurse on submanagers if you need parent-child edges; an unfiltered query exposes transitive descendants. Choose whether to filter to `ENABLED`; don't treat a manager as a serving advertiser. De-duplicate advertisers reached by several roots while retaining a valid login route. A metrics query targeted at a manager fails with `QueryError.REQUESTED_METRICS_FOR_MANAGER`; report separately against each serving customer. [Account hierarchy][hierarchy] · [Manager metrics error][manager]
3. Query metadata separately from performance so non-serving entities don't disappear from the catalog. In these examples, each row is returned from its own `Search` query on the target customer:

   | `FROM` | Representative `SELECT` fields |
   | --- | --- |
   | [`customer`][customer] | `customer.resource_name`, `customer.id`, `customer.descriptive_name`, `customer.manager`, `customer.status`, `customer.currency_code`, `customer.time_zone` |
   | [`campaign`][campaign] | `campaign.resource_name`, `campaign.id`, `campaign.name`, `campaign.status`, `campaign.advertising_channel_type` |
   | [`ad_group`][group] | `ad_group.resource_name`, `ad_group.id`, `ad_group.campaign`, `ad_group.name`, `ad_group.status` |
   | [`ad_group_ad`][ad] | `ad_group_ad.resource_name`, `ad_group_ad.ad_group`, `ad_group_ad.status`, `ad_group_ad.ad.id`, `ad_group_ad.ad.type`, optionally `ad_group_ad.ad.name` |

   Keep resource names as keys and join by the parent references; an ad-group ad has a composite resource name (`customers/{customer}/adGroupAds/{ad_group}~{ad}`). Ad names are only supported on some ad types; don't require them. Preserve status rather than silently filtering all metadata to enabled entities. This hierarchy fits ordinary ad groups, e.g. Search campaigns. Performance Max instead uses `asset_group`; `ad_group` and `ad_group_ad` won't expose its rows. Treat that path as a separate capability rather than assigning synthetic ad-group IDs to Performance Max. [Resource names][headers] · [Ad fields][ad] · [Performance Max reporting][pmax]

## Request daily performance

`POST /v26/customers/{customer_id}/googleAds:search` with `Content-Type: application/json` and a JSON body `{"query":"<GAQL>"}`. `:searchStream` uses the same GAQL and target and returns the same logical rows. GAQL uses one `FROM` resource, no arbitrary SQL joins, and snake_case field names; use v26 field compatibility tables (`selectable_with`) or `GoogleAdsFieldService` for dynamic field discovery. The report's grain is the `FROM` resource plus selected segments. A date predicate alone filters the window; selecting `segments.date` makes it daily and requires a finite date range. [REST Search][rest] · [GAQL structure][gaql] · [Segmentation][seg] · [Field metadata service][fieldservice]

```sql
SELECT ad_group_ad.resource_name, segments.date,
       metrics.cost_micros, metrics.impressions, metrics.clicks,
       metrics.conversions, metrics.conversions_value
FROM ad_group_ad
WHERE segments.date BETWEEN '2026-11-01' AND '2026-11-30'
ORDER BY segments.date, ad_group_ad.resource_name
```

For native account, campaign or ad-group totals, issue separate queries with the corresponding resource and its `resource_name` in place of `ad_group_ad` and keep the same date and metric projection. All five metrics and the date segment are listed for these four resources. Do not equate higher-level totals with sums over a subset of lower-level rows (e.g. campaigns not represented at ad-group-ad grain). Dates are in the serving customer's time zone, not UTC. Daily granularity has a 37-month lookback; older daily queries fail with `DateRangeError.REQUESTED_DATE_GRANULARITY_NOT_SUPPORTED` in v26. Eligible coarser reports can go back up to 11 years under Google's date-range rules. [Customer fields][customer] · [Campaign fields][campaign] · [Ad-group fields][group] · [Ad fields][ad] · [Date ranges][dates]

| Field | Interpretation |
| --- | --- |
| `metrics.cost_micros` | Spend as `int64` in millionths of the account currency; retain micros until conversion for display. |
| `metrics.impressions`, `metrics.clicks` | Event counts as `int64`, not unique people. |
| `metrics.conversions`, `metrics.conversions_value` | `double` count/credit and value (not micros), limited to actions included in the Conversions metric. Don't coerce the count to an integer. `all_conversions` and `all_conversions_value` use the broader population. |

Default conversion reporting credits the ad interaction date; `conversions_by_conversion_date` and `conversions_value_by_conversion_date` instead use the conversion date with `segments.date`. An optional separate breakdown can query `segments.conversion_action` with compatible conversion metrics and use `FROM conversion_action` for action names/types/status. Do not treat attributed conversions or value as a store order/refund ledger. Conversion data isn't instant; re-read a recent configurable window and upsert at your report grain. Date-segmented search suppresses rows when all selected metrics are zero; get entity coverage from metadata and only fill date gaps downstream if needed. [Metrics reference][metrics] · [Conversion reporting][conv] · [Google Ads conversion date help][convtime] · [Data freshness][fresh] · [Zero-metric rows][zero]

## Results, pagination and failures

- Example REST `Search` response (single final page; illustrative values):

  ```json
  {
    "results": [{
      "adGroupAd": {"resourceName": "customers/1234567890/adGroupAds/200~300"},
      "segments": {"date": "2026-11-01"},
      "metrics": {"costMicros": "2450000", "impressions": "100", "clicks": "8", "conversions": 1.5, "conversionsValue": 42.5}
    }],
    "fieldMask": "adGroupAd.resourceName,segments.date,metrics.costMicros,metrics.impressions,metrics.clicks,metrics.conversions,metrics.conversionsValue"
  }
  ```

  These are nested `GoogleAdsRow` messages, not flat CSV. ProtoJSON uses lowerCamelCase and string-encoded 64-bit integers (including IDs); doubles are numbers in this example. Don't assume every optional field is present. `Search` also supports optional count and summary settings via `searchSettings`; keep any `summaryRow` distinct from detail rows. [REST JSON mapping][json] · [ProtoJSON][proto] · [Row][row] · [Search response][response] · [Search settings][settings]
- **Paged `Search`:** at most 10,000 rows per page, fixed; do not send `pageSize` (`RequestError.PAGE_SIZE_NOT_SUPPORTED`). Return the opaque `nextPageToken` as `pageToken` in a new POST to the same customer with the identical query. No token means done; tokens expire after a short TTL (Google says around two hours), so restart the query if a token expires. `LIMIT` is a query result cap, not a page-size control. **`SearchStream`:** one request, no page tokens, REST top-level JSON array of response batches (each with `results`, and a separate summary batch if requested), or server-streamed messages over gRPC. No async report ID or polling for either method. For an interrupted stream, retry the partition and make ingestion idempotent rather than assuming a resumable cursor. [Paging][paging] · [GAQL structure][gaql] · [Streaming][streaming] · [REST stream shape][rest] · [Stream request][streamreq] · [Stream response][streamresp]
- **Limits:** per Cloud project in a sliding 24-hour window: Test 15,000 operations on test accounts only; Explorer 2,880 production and 15,000 test; Basic 15,000 across both; Standard no daily cap, but other limits still apply. One initial `Search` or `SearchStream` counts as one operation; valid cached next pages don't add daily operations, but still count against short-term RPC rate limits. Invalid/expired token requests can consume quota. Short-term rate limiting is enforced independently on customer IDs and projects; no fixed general QPS is promised. Google documents a 64 MB gRPC inbound response limit in its libraries; narrow projections/date slices or use streaming to address oversize responses. Expensive queries can hit resource-consumption limits independently of daily quotas. [Access levels][access] · [Quotas][quota] · [Rate limits][rate] · [Query resource usage][resource]
- **Errors:** inspect HTTP/gRPC status and structured `GoogleAdsFailure` details where present (`errors[]`, typed `errorCode`, message, location, request ID); for REST standard requests these are in the error body, and for gRPC they are in trailing metadata. Capture `request-id` for diagnostics (stream responses carry `requestId`). Treat malformed GAQL/unsupported fields, incorrect customer IDs and permission failures as corrective work, not blind retries. On expired auth, refresh; retry only transient errors with bounded exponential backoff and jitter; throttle on `RESOURCE_TEMPORARILY_EXHAUSTED`. Distinguish temporary throttling from daily quota exhaustion or a too-large response. [Error handling][errors] · [Rate limits][rate] · [Quotas][quota]

## Local → Google: what must change

Configure origin, trusted TLS, token source, optional manager login ID and target customer discovery separately from the query/decoder. Local mode uses synthetic IDs and a local-only token source; live mode uses Google's HTTPS endpoint, a properly authorized identity and a Cloud project with production access for serving data. Never forward a live bearer token to a local/custom origin. An official test hierarchy can exercise discovery and metadata, but cannot serve ads and returns no serving metrics (impressions, cost, conversions); it cannot replace seeded analytical fixtures or a live serving account for data-parity checks. [REST requests][rest] · [Account access][headers] · [Access levels][access] · [Test accounts][test]

For the lab, test manager-vs-target routing, sparse rows, integer/double JSON types, missing final token, pagination beyond 10,000 rows, expired tokens and structured query/permission/throttle errors. Mirror a documented GAQL subset and explicitly reject unsupported combinations instead of returning invented data. That's the practical boundary of an endpoint-and-credentials switch: same supported queries and response contract, not identical IDs, freshness, field coverage, entitlements or data.

[release]: https://developers.google.com/google-ads/api/docs/release-notes#v26-top
[sunset]: https://developers.google.com/google-ads/api/docs/sunset-dates
[version]: https://developers.google.com/google-ads/api/docs/concepts/versioning
[libs]: https://developers.google.com/google-ads/api/docs/client-libs
[py]: https://developers.google.com/google-ads/api/docs/client-libs/python/configuration
[rest]: https://developers.google.com/google-ads/api/rest/common/search
[cloud]: https://developers.google.com/google-ads/api/docs/oauth/cloud-project
[oauth]: https://developers.google.com/google-ads/api/docs/oauth/overview
[sa]: https://developers.google.com/google-ads/api/docs/oauth/service-accounts
[headers]: https://developers.google.com/google-ads/api/docs/concepts/call-structure
[token]: https://developers.google.com/google-ads/api/docs/api-policy/developer-token#access-levels-cloud-project
[restauth]: https://developers.google.com/google-ads/api/rest/auth
[access]: https://developers.google.com/google-ads/api/docs/api-policy/access-levels
[list]: https://developers.google.com/google-ads/api/docs/account-management/listing-accounts
[hierarchy]: https://developers.google.com/google-ads/api/docs/account-management/get-account-hierarchy
[manager]: https://developers.google.com/google-ads/api/reference/rpc/v26/QueryErrorEnum.QueryError#requested_metrics_for_manager
[customer]: https://developers.google.com/google-ads/api/fields/v26/customer
[campaign]: https://developers.google.com/google-ads/api/fields/v26/campaign
[group]: https://developers.google.com/google-ads/api/fields/v26/ad_group
[ad]: https://developers.google.com/google-ads/api/fields/v26/ad_group_ad
[pmax]: https://developers.google.com/google-ads/api/performance-max/reporting
[gaql]: https://developers.google.com/google-ads/api/docs/query/structure
[seg]: https://developers.google.com/google-ads/api/docs/reporting/segmentation
[fieldservice]: https://developers.google.com/google-ads/api/reference/rpc/v26/GoogleAdsFieldService
[dates]: https://developers.google.com/google-ads/api/docs/query/date-ranges
[metrics]: https://developers.google.com/google-ads/api/fields/v26/metrics
[conv]: https://developers.google.com/google-ads/api/docs/conversions/reporting
[convtime]: https://support.google.com/google-ads/answer/6270625?hl=en
[fresh]: https://support.google.com/google-ads/answer/2544985?hl=en
[zero]: https://developers.google.com/google-ads/api/docs/reporting/zero-metrics
[json]: https://developers.google.com/google-ads/api/rest/design/json-mappings
[proto]: https://protobuf.dev/programming-guides/json/
[row]: https://developers.google.com/google-ads/api/reference/rpc/v26/GoogleAdsRow
[response]: https://developers.google.com/google-ads/api/reference/rpc/v26/SearchGoogleAdsResponse
[settings]: https://developers.google.com/google-ads/api/reference/rpc/v26/SearchSettings
[paging]: https://developers.google.com/google-ads/api/docs/reporting/paging
[streaming]: https://developers.google.com/google-ads/api/docs/reporting/streaming
[streamreq]: https://developers.google.com/google-ads/api/reference/rpc/v26/SearchGoogleAdsStreamRequest
[streamresp]: https://developers.google.com/google-ads/api/reference/rpc/v26/SearchGoogleAdsStreamResponse
[quota]: https://developers.google.com/google-ads/api/docs/best-practices/quotas
[rate]: https://developers.google.com/google-ads/api/docs/productionize/rate-limits
[resource]: https://developers.google.com/google-ads/api/docs/productionize/manage-data-efficiently
[errors]: https://developers.google.com/google-ads/api/docs/best-practices/understand-api-errors
[test]: https://developers.google.com/google-ads/api/docs/best-practices/test-accounts
