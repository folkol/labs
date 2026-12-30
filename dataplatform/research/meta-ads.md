# Meta Marketing API: analytical reads

**Research date:** 2026-12-30. **Target: Graph/Marketing API `v27.0`.** Meta lists it as introduced on November 4, 2026 and still available; its Business SDK 27.0.2 pins the same wire version. This is a documented contract, not an authenticated live test. Sources: [Marketing API version schedule], [v27.0 changes], [SDK version pin].

## Endpoint and credentials

- Use a configurable HTTP origin and version prefix: production is `https://graph.facebook.com/v27.0`; the lab should serve the same versioned paths at its own origin. All production Graph endpoints require HTTPS. Send explicit `fields` on reads; encode JSON-valued parameters such as `time_range` as a single parameter value, not nested query keys. Meta's Insights examples use `access_token` in the GET query or POST form. Treat tokens, app secrets and continuation URLs as secrets; never log raw query strings. Sources: [Graph request guide], [Insights overview], [Insights account edge], [Insights practices].
- Use a Meta app with the Marketing API product and a user access token with `ads_read` for the read-only integration. OAuth consent alone is not asset access: the principal also needs access to the actual ad account. For unattended pulls, a business can assign assets and issue a system user token with `ads_read`; scope the assignment to the needed accounts and plan for expiration or revocation. If **Require App Secret** is enabled, the server must send `appsecret_proof` as well. These are production access checks, including on Limited access, not sandbox credentials. Sources: [Authorization], [Access tokens], [Secure Graph requests], [Insights overview].
- Third-party advertiser access requires Advanced Access to the relevant permission; this is distinct from the **Marketing API Access Tier** (Limited by default, Full after review), which controls rate limits and business/system-user capabilities. Plan for App Review and any required business verification. The local token, synthetic account IDs and synthetic report-run IDs will not work on Meta. Sources: [Authorization], [Access tokens].
- Client choice matters: Meta's pinned Python SDK exposes an API version override, but its normal tuple-path dispatch defaults to `FacebookSession.GRAPH`, and the SDK initializer does not expose a Graph origin setting. The low-level call has `url_override`; that is not an endpoint switch for every generated edge/paginator. For the Rust lab contract, use a configurable HTTP client (or verify the SDK's transport seam end to end) instead of assuming every stock SDK can be pointed at the lab. Sources: [SDK transport], [SDK session].

## Account discovery and metadata

Version-prefix each path below. The account Graph ID has `act_` in it; `account_id` in metadata and Insights is the bare numeric string. Keep both as strings and join using the bare ID. Discover metadata separately from Insights so an object need not have report rows to be known. Sources: [Account node], [Insights account edge], [Graph request guide].

| GET path | Suggested explicit fields | Source |
| --- | --- | --- |
| `/me/adaccounts` | `id,account_id,name,account_status,currency,timezone_name` | [SDK discovery example], [SDK User edge], [Account node] |
| `/act_{account_id}` | Same fields; single-account lookup (or seed the known account ID for a service credential) | [Account node] |
| `/act_{account_id}/campaigns` | `id,account_id,name,objective,effective_status` | [Campaign edge], [Campaign node] |
| `/act_{account_id}/adsets` | `id,account_id,campaign_id,name,effective_status,attribution_spec` | [Ad set edge], [Ad set node] |
| `/act_{account_id}/ads` | `id,account_id,campaign_id,adset_id,name,effective_status,creative` | [Ad edge], [Ad node] |

The account edges are enough for a bulk reader; `/{campaign_id}/adsets` and `/{adset_id}/ads` also support hierarchical traversal, and `/{id}?fields=...` reads a single node. If business-portfolio discovery is required, Meta also documents `/{business_id}/owned_ad_accounts` and `/{business_id}/client_ad_accounts`; keep this outside the minimal user-discovery contract and check business access separately. Source: [Campaign ad sets], [Ad set ads], [Graph request guide], [Owned ad accounts], [Client ad accounts], [Authorization].

List edges return `data` and, when supplied, `paging` (cursors and `next`/`previous` links). Continue only while `paging.next` exists; `cursors.after` can be present on the last page, and even an empty page can have a `next` link. Keep cursors opaque. Bind absolute paging links to the configured origin before following them or rebuild the same request at that origin with the returned `after` when cursor paging is available; preserve the original fields and filters. The lab should generate links to its own client-facing origin, never to Meta. Sources: [Graph paging], [SDK transport].

## Daily performance and purchase measures

Use `GET /v27.0/act_{account_id}/insights` for synchronous reporting. Insights is also an edge on individual campaigns, ad sets and ads. For the baseline pull, ask for `level=ad` with `time_increment=1` and a bounded `time_range`; omit breakdowns initially. `level` accepts `account`, `campaign`, `adset` and `ad`; it determines row grain and applicable IDs, not the starting node. `time_increment` defaults to `all_days`; `time_ranges` overrides both the single range and the increment. Reporting days use the account's timezone. Sources: [Insights overview], [Insights account edge], [Insights practices].

Example with invented identifiers and dates (query parameters shown decoded):

```text
GET /v27.0/act_123/insights
level=ad
time_range={"since":"2026-12-01","until":"2026-12-07"}
time_increment=1
fields=account_id,campaign_id,adset_id,ad_id,date_start,date_stop,account_currency,spend,impressions,clicks,actions,action_values
access_token=<token>
```

Illustrative row in the Graph list envelope, not a live response:

```json
{
  "data": [{
    "account_id": "123", "campaign_id": "456", "adset_id": "789", "ad_id": "101112",
    "date_start": "2026-12-01", "date_stop": "2026-12-01", "account_currency": "USD",
    "spend": "12.34", "impressions": "810", "clicks": "19",
    "actions": [{"action_type": "offsite_conversion.fb_pixel_purchase", "value": "2"}],
    "action_values": [{"action_type": "offsite_conversion.fb_pixel_purchase", "value": "87.50"}]
  }]
}
```

- `spend`, `impressions` and `clicks` are numeric strings; use decimal arithmetic for spend and keep its account currency. `clicks` is not link clicks; request `inline_link_clicks` separately if needed. Follow the same paging contract as discovery and don't interpret no row as a supplied zero. Sources: [Insights overview], [Insights account edge], [Graph paging].
- `actions` and `action_values` are lists of `AdsActionStats`, with `action_type` and numeric-string `value` (and potentially attribution-window fields). Pick one named event and use its count/value pair: `offsite_conversion.fb_pixel_purchase` is a web-pixel purchase; `omni_purchase` is another purchase action type, not a second bucket to add. The edge separately lists `conversions` and `conversion_values`, also as `AdsActionStats` arrays; Meta does not describe them there as scalar totals or aliases for the `actions` pair. Parse by action type and retain missing separately from explicit zero. Sources: [Insights account edge], [AdsActionStats], [Insights overview].
- This is attributed reporting, not store revenue or an order feed. Meta says to configure tracking (e.g. Meta Pixel or Conversions API); its dated Insights warning says Meta uses ad-set attribution settings and mixed reporting time (on-Meta actions by impression time, off-Meta actions such as web purchases by conversion time). Older text on the same page and the generated parameter table still describe `use_unified_attribution_setting` and `action_report_time`; don't rely on those overrides for v27.0. Re-read recent dates rather than assuming immutability: Meta says metrics can keep updating after delivery ends. Sources: [Insights overview], [Insights practices], [Insights account edge].

## Async, limits and failure handling

1. `POST /v27.0/act_{account_id}/insights` with the same report inputs in the form creates a report job, not an ad object. It returns `report_run_id`. The edge reference declares a numeric string, but Meta's guide illustrates an integer; keep it as an opaque string internally and accept either JSON representation without losing digits. Meta says the report ID expires after 30 days. Sources: [Insights account edge], [Insights practices].
2. Poll `GET /v27.0/{report_run_id}?fields=id,async_status,async_percent_completion,error_code,error_subcode,error_message,error_user_title,error_user_msg`. Wait through `Job Not Started`, `Job Started` and `Job Running`; fetch only when `Job Completed` and completion is `100`. Treat `Job Failed` and `Job Skipped` as terminal; diagnose or resubmit as appropriate rather than polling them indefinitely. Field-level error diagnostics are documented from v25.0 onward. Use bounded, paced polling; Meta notes heavy jobs can take up to an hour including retries. Sources: [Insights practices], [SDK Report Run], [Insights error codes].
3. Retrieve `GET /v27.0/{report_run_id}/insights` and page its `data` just like the sync result. The separate human-readable export endpoint is unversioned and explicitly unsuitable as an integration contract. Sources: [Report Run results], [Insights practices], [Graph paging].

| Condition | Reader behavior | Sources |
| --- | --- | --- |
| History limit (`3018`); `maximum` vs. retired `lifetime` | Don't request a start more than 37 months back; don't assume unlimited lab history can be requested from Meta. | [Insights account edge] |
| Sync timeout (`100/1504018` or `2/1504038`) | Split dates or request fewer fields/objects; use async where appropriate. | [Insights error codes], [Insights practices] |
| Data-per-call too large (`100/1487534`; async report too large `-3/1504045`) | Reduce date range, objects, metrics or breakdown cardinality. A smaller output page doesn't necessarily reduce work needed to compute the report; both sync and async are constrained. | [Insights practices], [Insights error codes] |
| Throttled (e.g. Insights `4/1504022` or `4/1504039`, ad-account `17` or `613`, business-use-case `80000` family) | Pace by account/app; back off when throttled. Read `X-FB-Ads-Insights-Throttle`, `X-Ad-Account-Usage` and `X-Business-Use-Case-Usage` when present. Rate/load limits depend on tier and query cost; sync and async Insights share load limits. | [Marketing rate limits], [Insights practices], [Insights error codes] |
| Invalid token (`190`), insufficient permissions (e.g. Insights `100/3191001`), invalid parameters or unsupported breakdowns | Repair authorization or request rather than retrying unchanged. Parse Graph's `error` object (`message`, `type`, `code`, optional `error_subcode`, `fbtrace_id`) in addition to HTTP status. Async job errors are fields on the polled object, not necessarily a Graph error envelope. | [Graph errors], [Insights account edge], [Insights error codes], [Insights practices] |

**Lab contract to carry forward:** same versioned paths, auth parameter and metadata fields; account-local daily ad Insights with string numerics and typed purchase stats; cursor pagination, report-job state and representative Graph errors. Make origin, version, credential source and account selection deployment configuration, and test that discovery, polling and page two all stay on that origin. A config-only switch is a goal for the transport, not a promise of equivalence for access, historical retention, throttling or measured conversions. No production calls or deployment were performed for this research.

[Marketing API version schedule]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/marketing-api-changelog
[v27.0 changes]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/marketing-api-changelog/version27.0
[SDK version pin]: https://github.com/meta/facebook-python-business-sdk/blob/27.0.2/facebook_business/apiconfig.py
[SDK transport]: https://github.com/meta/facebook-python-business-sdk/blob/27.0.2/facebook_business/api.py
[SDK session]: https://github.com/meta/facebook-python-business-sdk/blob/27.0.2/facebook_business/session.py
[SDK discovery example]: https://github.com/meta/facebook-python-business-sdk/tree/27.0.2#ad-account
[SDK User edge]: https://github.com/meta/facebook-python-business-sdk/blob/27.0.2/facebook_business/adobjects/user.py#L418-L438
[SDK Report Run]: https://github.com/meta/facebook-python-business-sdk/blob/27.0.2/facebook_business/adobjects/adreportrun.py
[Graph request guide]: https://developers.facebook.com/docs/graph-api/using-graph-api/
[Graph paging]: https://developers.facebook.com/docs/graph-api/results/#paging
[Graph errors]: https://developers.facebook.com/docs/graph-api/guides/error-handling/
[Secure Graph requests]: https://developers.facebook.com/docs/graph-api/guides/secure-requests/
[Authorization]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization
[Access tokens]: https://developers.facebook.com/documentation/facebook-login/guides/access-tokens
[Account node]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account
[Campaign edge]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/campaigns
[Ad set edge]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/adsets
[Ad edge]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/ads
[Campaign node]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-campaign-group
[Ad set node]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-campaign
[Ad node]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/adgroup
[Campaign ad sets]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-campaign-group/adsets
[Ad set ads]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-campaign/ads
[Owned ad accounts]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/business/owned_ad_accounts
[Client ad accounts]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/business/client_ad_accounts
[Insights overview]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights
[Insights account edge]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/reference/ad-account/insights
[Insights practices]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights/best-practices
[Insights error codes]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/insights/error-codes
[AdsActionStats]: https://developers.facebook.com/docs/marketing-api/reference/ads-action-stats/
[Report Run results]: https://developers.facebook.com/docs/marketing-api/reference/ad-report-run/insights/
[Marketing rate limits]: https://developers.facebook.com/documentation/ads-commerce/marketing-api/overview/rate-limiting
