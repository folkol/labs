# Microsoft Advertising analytical reads — REST v13

Use the Microsoft Advertising (Bing Ads) **REST/JSON v13** contract for the lab. Microsoft documents both REST and SOAP under v13; REST is not the `.svc` SOAP endpoint with a JSON body. The findings below are from Microsoft Learn and Microsoft's generated REST SDK; no authenticated calls were run. [Release notes][release] · [REST SDK][sdk]

## Client and credentials

Use three configurable HTTPS base origins. All API operations in the table below are JSON `POST`s, including reads; the report file is downloaded separately from a URL supplied at runtime. Microsoft shows full production and sandbox URLs in each operation reference, and its REST SDK uses POST with `application/json`. [REST client code][reportapi] · [Customer client code][customerapi] · [Campaign client code][campaignapi]

| Service | Production origin | Sandbox origin |
| --- | --- | --- |
| Customer Management | `https://clientcenter.api.bingads.microsoft.com` | `https://clientcenter.api.sandbox.bingads.microsoft.com` |
| Campaign Management | `https://campaign.api.bingads.microsoft.com` | `https://campaign.api.sandbox.bingads.microsoft.com` |
| Reporting | `https://reporting.api.bingads.microsoft.com` | `https://reporting.api.sandbox.bingads.microsoft.com` |

- **Live OAuth:** Register an Entra application and redirect URI, have a Microsoft Advertising user consent in a browser using the authorization-code flow, and request `https://ads.microsoft.com/msads.manage` and `offline_access`. The Microsoft identity endpoints are `https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize` and `/token` under the same prefix. Exchange the code and refresh via form-encoded POSTs; honor `expires_in`, persist replacement refresh tokens securely, and handle re-consent if refresh is revoked or fails permanently. A confidential web application supplies its secret at the token endpoint. The token is delegated user access, not an app-only or password credential; production sign-in can require MFA. [OAuth][oauth] · [Registration][register] · [Consent][consent] · [Token exchange][tokens]
- **API headers:** Send `Authorization: Bearer <access_token>` and `DeveloperToken` on every operation in scope. Send `CustomerId` (the manager account context the user is operating from) and `CustomerAccountId` (the advertiser account) on Campaign Management and Reporting calls. `CustomerAccountId` must match any required body `AccountId`. A developer token gives API access, not extra account permissions; a Viewer can perform reads within granted scope. [Get started][start] · [Account hierarchy and permissions][hierarchy] · [SearchAccounts][search] · [GetCampaignsByAccountId][campaigns] · [SubmitGenerateReport][submit]
- **Sandbox is a separate profile:** Microsoft documents the same Entra host, separate advertising credentials/accounts, your own app ID in both environments, and a universal developer token only for sandbox. Its synthetic report data may take a few hours after keyword creation. The four performance report types below can return sandbox data; many other types may return no download URL. Sandbox is not a capacity test or evidence of live performance. [Sandbox][sandbox]

## Discovery and metadata

| Operation and REST path | Request and result |
| --- | --- |
| [GetUser][user] `/CustomerManagement/v13/User/Query` | Send `{}` or null `UserId` to get the authenticated user. Read `User.Id` and `CustomerRoles` (manager IDs, account IDs, linked account IDs, roles). |
| [SearchAccounts][search] `/CustomerManagement/v13/Accounts/Search` | Send `Predicates: [{"Field":"UserId","Operator":"Equals","Value":"<User.Id>"}]` and `PageInfo: {"Index":0,"Size":100}`. Returns `Accounts[]` of `AdvertiserAccount`, including ID, name, number, lifecycle status, `ParentCustomerId`, `CurrencyCode` and `TimeZone`. `SearchAccounts` normally takes one predicate; a lifecycle status predicate needs another predicate. |
| [GetAccount][account] `/CustomerManagement/v13/Account/Query` | Optional refetch by `AccountId`; returns one `Account`. |
| [GetCampaignsByAccountId][campaigns] `/CampaignManagement/v13/Campaigns/QueryByAccountId` | Send `AccountId` and explicit `CampaignType` (defaults to `Search`, not all types); returns `Campaigns[]` including ID, name, status and campaign type. |
| [GetAdGroupsByCampaignId][groups] `/CampaignManagement/v13/AdGroups/QueryByCampaignId` | Send `CampaignId`; returns `AdGroups[]` including ID, name, status and group type. |
| [GetAdsByAdGroupId][ads] `/CampaignManagement/v13/Ads/QueryByAdGroupId` | Send `AdGroupId` and `AdTypes` (one or more). Returns `Ads[]` including ID, status, editorial status, final URLs and a `Type` discriminator with subtype-specific creative fields, e.g. headlines and descriptions on a [responsive search ad][rsa]. |

`SearchAccounts` has a zero-based numbered page, with a maximum `Size` of **1,000** and no continuation token in the response. Request a nonzero size, optionally order by `Id` (one sort key), and increment until a short or empty page. The three campaign hierarchy calls have no paging field; fan out by parent and handle empty arrays. Keep IDs lossless: the REST examples represent long IDs as decimal strings. The account's parent manager is useful metadata, but an agency or linked account can be accessed through a different authorized manager context; retain the manager/account pair rather than deriving it from the login or the advertiser account number. [Paging][paging] · [Hierarchy][hierarchy] · [Get started discovery example][start] · [Campaigns][campaigns] · [Ad groups][groups] · [Ads][ads]

For the initial traditional hierarchy, a concrete slice is `CampaignType: "Search"` and `AdTypes: ["ResponsiveSearch"]`. An unfiltered-looking read is not a complete production inventory: campaign and ad types must be covered deliberately. In particular Performance Max uses asset groups instead of traditional ad groups and ads, with its own [metadata read][assetget] and [performance report][assetreport]; this slice does not simulate that path. [Campaign types][types] · [Responsive search ad][rsa] · [Performance Max][pmax]

## Daily performance

[SubmitGenerateReport][submit] at `/Reporting/v13/GenerateReport/Submit` takes a `ReportRequest` envelope with a concrete `Type` discriminator. Example for one authorized advertiser account, a closed date and one row grain (subject to data availability): [Ad performance request][adreq] · [Ad performance columns][adcols] · [REST request model][reqmodel]

```json
{
  "ReportRequest": {
    "Type": "AdPerformanceReportRequest",
    "ReportName": "Daily ad performance",
    "Aggregation": "Daily",
    "Format": "Csv",
    "FormatVersion": "2.0",
    "ExcludeReportFooter": true,
    "ReturnOnlyCompleteData": true,
    "Scope": {"AccountIds": ["123456789"]},
    "Time": {
      "CustomDateRangeStart": {"Year": 2026, "Month": 1, "Day": 15},
      "CustomDateRangeEnd": {"Year": 2026, "Month": 1, "Day": 15},
      "ReportTimeZone": "PacificTimeUSCanadaTijuana"
    },
    "Columns": [
      "TimePeriod", "AccountId", "CampaignId", "AdGroupId", "AdId",
      "CurrencyCode", "Spend", "Impressions", "Clicks", "ConversionsQualified", "Revenue"
    ]
  }
}
```

- **Grain and joins:** `TimePeriod` is needed for `Daily`; if omitted the report falls back to `Summary`. Daily output uses `yyyy-mm-dd`. Attribute columns such as device or network split the grain, so omit them unless wanted. The output is not an inventory or dense calendar: use metadata to enumerate entities even when there are no performance rows, and do not drop a row just because impressions are zero. Join on the advertiser account and entity IDs, not names. [Ad columns][adcols] · [Report content, grouping and time][reports]
- **Metrics:** `Spend` is ad cost; keep currency alongside it. `Impressions` and `Clicks` are counts. Use `ConversionsQualified`, not the deprecated `Conversions` column (deprecated fields can return zero); qualified counts can be fractional. For goals excluded from bidding, `ConversionsQualified` and `Revenue` omit their data; use `AllConversionsQualified` and `AllRevenue` together when the question calls for all goals. `Revenue` is optional conversion value reported by the advertiser, not store revenue or an order ledger. Do not equate conversion counts to orders. [Ad columns][adcols]
- **Other grains:** Use [AccountPerformanceReportRequest][acctreq], [CampaignPerformanceReportRequest][campreq], or [AdGroupPerformanceReportRequest][groupreq] with their own scopes and column sets if consumers need native totals, not a sum of only the ad entities the connector discovered. Their [account][acctcols], [campaign][campcols] and [ad-group][groupcols] column lists also expose `Spend`, `Impressions`, `Clicks`, `ConversionsQualified` and `Revenue`. If a report type does not expose a currency column, join the account currency; do not aggregate money across currencies without conversion. [Account metadata][search] · [Performance Max caveat][pmax]
- **Dates and limits:** Use either custom `{Year,Month,Day}` start/end dates or `PredefinedTime`, not both. Start must be on or before end, and end cannot be after today. `ReportTimeZone` defines “today” for the requested period (defaults to Pacific); Microsoft documents the downloaded data as UTC-relative. It does not turn the report into an account-local order-day ledger. `ReturnOnlyCompleteData=true` cannot be used with a range including today and can return error `2004` for a closed range not yet processed. To model provisional data use `false` and preserve header completeness metadata. Microsoft notes processing delays of up to two hours for clicks and three for conversions, and later adjustments are possible; re-read a recent window rather than treating an earlier extraction as immutable. [Report time][time] · [Reporting time zones and completeness][reports] · [Request options][adreq]
- **Scope and retention:** Ad performance scope is a union of up to 1,000 account IDs, 300 campaigns and 300 ad groups, with at least one of the three sets. Start with one account per job. Daily account/campaign/ad-group/ad performance retention is listed as **36 months**, not a guaranteed maximum request span. Error `2013` says the service puts the maximum custom dates in error `Details`; split long backfills by date and keep bounded report concurrency. [Ad scope][scope] · [Retention][retention] · [Operation error codes][codes]

## Report jobs, files and failures

1. Submit returns `{ "ReportRequestId": "…" }`, not result rows. Keep this opaque string (up to 40 characters). Poll [PollGenerateReport][poll] at `/Reporting/v13/GenerateReport/Poll` with `{"ReportRequestId":"…"}` and the same user and account context. The REST operation references say the ID is valid for **at most one day**; the general download guide says **two days**. Use the more conservative operation contract and handle earlier invalid/not-found results. [Submit][submit] · [Poll][poll] · [Download guide][download]
2. Poll returns `{"ReportRequestStatus":{"Status":"Pending|Success|Error","ReportDownloadUrl":…}}`. Back off on `Pending`; Microsoft suggests 2–15 minutes for most production workloads, with the option to persist the ID and resume later after prolonged polling. `Error` is terminal for that job: resubmit if retry is appropriate, and retain `TrackingId` for diagnostics. `Success` with a null/missing URL means no data, not another pending state. [Download guide][download] · [Status type][statustype] · [Status object][status]
3. On success with a URL, download it promptly as supplied. The URL lasts **five minutes** from retrieval and the download domain may change; repoll for a fresh URL if it expires. Treat it as opaque and do not send advertising API credential headers to the download origin. Unzip the file, then parse CSV (default; TSV and XML are also documented). No result pagination: each successful job yields one downloadable report or no data. CSV columns are in request order; by default the file has report metadata, column headers and a footer, independently suppressible. `FormatVersion: "2.0"` removes grouping commas from selected values such as revenue. Preserve report header metadata if checking freshness (`Last Completed Available Day/Hour` are UTC even if suffixed `(GMT)`; `Potential Incomplete Data` flags possible lag). [Status object][status] · [Download guide][download] · [Report format][format] · [Report layout and format versions][reports]
4. Check HTTP status **and** the service fault or job status. Microsoft's REST Reporting client models HTTP 400/401/403/500 as `ApplicationFault`; capture `TrackingId` from a response header or fault when present and parse `OperationErrors` (`Code`, `ErrorCode`, `Message`, `Details`), with fallback for non-JSON transport failures. SOAP-only guidance that faults are all HTTP 500 does not apply to REST. Fix `105` (auth/environment), `106` or `2003` (permission/scope), and invalid report options such as `2005` (complete-data/time mismatch) before retrying. Refresh on `109` (token expired). `117 CallRateExceeded`: wait 60 seconds and reduce call rate. `207 ConcurrentRequestOverLimit`: wait for previous jobs to finish (the code table also uses 207 elsewhere, so look at the symbolic code). Defer `2004` for availability; for `2100`/`2101` check the stored ID/context and resubmit if expired. Use bounded retries/backoff for transient failures, and distinguish retries of polling or download from a new submit that may enqueue another job. [REST Reporting client][reportapi] · [REST fault model][fault] · [OperationError][operr] · [Error codes][codes] · [Troubleshooting][errors]

## Endpoint-switch implications for the lab

Build the lab around the same v13 routes, headers, IDs, pagination, discriminated JSON and ZIP/CSV report state machine. A single local origin can serve all three configured bases, plus its own report download URLs. Give fixtures a distinct credential source and support empty results, expired URLs, provisional days, late adjustments, and throttle faults. Keep the job/poll code common, with a shorter local polling interval. The move to live should be configuration and credential onboarding, not a protocol rewrite: switch all three bases, enable real user OAuth/refresh with registered redirect, supply a production developer token, and rediscover the authorized manager/account IDs (never carry over local IDs or report handles). Check clients for hard-coded service or download hosts, sandbox-only tokens, missing HTTPS, and default `Search`-only discovery before calling them portable. Any SDK that cannot override the relevant hosts is not plug-compatible with the local profile; direct HTTP in Rust avoids that constraint. The lab's v13 REST subset is not a drop-in for existing SOAP callers or unsupported production campaign types. [REST SDK host configuration][hostconfig] · [Sandbox][sandbox] · [Hierarchy][hierarchy] · [Poll][poll] · [Download URL rules][status]

[release]: https://learn.microsoft.com/en-us/advertising/guides/release-notes?view=bingads-13
[sdk]: https://github.com/BingAds/BingAds-PHP-REST-SDK/tree/v13.0.31
[reportapi]: https://github.com/BingAds/BingAds-PHP-REST-SDK/blob/v13.0.31/src/Api/ReportingServiceApi.php
[customerapi]: https://github.com/BingAds/BingAds-PHP-REST-SDK/blob/v13.0.31/src/Api/CustomerManagementServiceApi.php
[campaignapi]: https://github.com/BingAds/BingAds-PHP-REST-SDK/blob/v13.0.31/src/Api/CampaignManagementServiceApi.php
[hostconfig]: https://github.com/BingAds/BingAds-PHP-REST-SDK/blob/v13.0.31/src/Configuration.php
[reqmodel]: https://github.com/BingAds/BingAds-PHP-REST-SDK/blob/v13.0.31/src/Model/ReportingService/AdPerformanceReportRequest.php
[fault]: https://github.com/BingAds/BingAds-PHP-REST-SDK/blob/v13.0.31/src/Model/ReportingService/ApplicationFault.php
[oauth]: https://learn.microsoft.com/en-us/advertising/guides/authentication-oauth?view=bingads-13
[register]: https://learn.microsoft.com/en-us/advertising/guides/authentication-oauth-register?view=bingads-13
[consent]: https://learn.microsoft.com/en-us/advertising/guides/authentication-oauth-consent?view=bingads-13
[tokens]: https://learn.microsoft.com/en-us/advertising/guides/authentication-oauth-get-tokens?view=bingads-13
[start]: https://learn.microsoft.com/en-us/advertising/guides/get-started?view=bingads-13
[hierarchy]: https://learn.microsoft.com/en-us/advertising/guides/account-hierarchy-permissions?view=bingads-13
[sandbox]: https://learn.microsoft.com/en-us/advertising/guides/sandbox?view=bingads-13
[user]: https://learn.microsoft.com/en-us/advertising/customer-management-service/getuser?view=bingads-13
[search]: https://learn.microsoft.com/en-us/advertising/customer-management-service/searchaccounts?view=bingads-13
[account]: https://learn.microsoft.com/en-us/advertising/customer-management-service/getaccount?view=bingads-13
[paging]: https://learn.microsoft.com/en-us/advertising/customer-management-service/paging?view=bingads-13
[campaigns]: https://learn.microsoft.com/en-us/advertising/campaign-management-service/getcampaignsbyaccountid?view=bingads-13
[groups]: https://learn.microsoft.com/en-us/advertising/campaign-management-service/getadgroupsbycampaignid?view=bingads-13
[ads]: https://learn.microsoft.com/en-us/advertising/campaign-management-service/getadsbyadgroupid?view=bingads-13
[types]: https://learn.microsoft.com/en-us/advertising/campaign-management-service/campaigntype?view=bingads-13
[rsa]: https://learn.microsoft.com/en-us/advertising/campaign-management-service/responsivesearchad?view=bingads-13
[pmax]: https://learn.microsoft.com/en-us/advertising/guides/performance-max?view=bingads-13
[assetget]: https://learn.microsoft.com/en-us/advertising/campaign-management-service/getassetgroupsbycampaignid?view=bingads-13
[assetreport]: https://learn.microsoft.com/en-us/advertising/reporting-service/assetgroupperformancereportrequest?view=bingads-13
[submit]: https://learn.microsoft.com/en-us/advertising/reporting-service/submitgeneratereport?view=bingads-13
[poll]: https://learn.microsoft.com/en-us/advertising/reporting-service/pollgeneratereport?view=bingads-13
[adreq]: https://learn.microsoft.com/en-us/advertising/reporting-service/adperformancereportrequest?view=bingads-13
[adcols]: https://learn.microsoft.com/en-us/advertising/reporting-service/adperformancereportcolumn?view=bingads-13
[acctreq]: https://learn.microsoft.com/en-us/advertising/reporting-service/accountperformancereportrequest?view=bingads-13
[campreq]: https://learn.microsoft.com/en-us/advertising/reporting-service/campaignperformancereportrequest?view=bingads-13
[groupreq]: https://learn.microsoft.com/en-us/advertising/reporting-service/adgroupperformancereportrequest?view=bingads-13
[acctcols]: https://learn.microsoft.com/en-us/advertising/reporting-service/accountperformancereportcolumn?view=bingads-13
[campcols]: https://learn.microsoft.com/en-us/advertising/reporting-service/campaignperformancereportcolumn?view=bingads-13
[groupcols]: https://learn.microsoft.com/en-us/advertising/reporting-service/adgroupperformancereportcolumn?view=bingads-13
[time]: https://learn.microsoft.com/en-us/advertising/reporting-service/reporttime?view=bingads-13
[scope]: https://learn.microsoft.com/en-us/advertising/reporting-service/accountthroughadgroupreportscope?view=bingads-13
[format]: https://learn.microsoft.com/en-us/advertising/reporting-service/reportformat?view=bingads-13
[reports]: https://learn.microsoft.com/en-us/advertising/guides/reports?view=bingads-13
[retention]: https://learn.microsoft.com/en-us/advertising/guides/report-data-retention-time-periods?view=bingads-13
[download]: https://learn.microsoft.com/en-us/advertising/guides/request-download-report?view=bingads-13
[status]: https://learn.microsoft.com/en-us/advertising/reporting-service/reportrequeststatus?view=bingads-13
[statustype]: https://learn.microsoft.com/en-us/advertising/reporting-service/reportrequeststatustype?view=bingads-13
[operr]: https://learn.microsoft.com/en-us/advertising/reporting-service/operationerror?view=bingads-13
[codes]: https://learn.microsoft.com/en-us/advertising/guides/operation-error-codes?view=bingads-13
[errors]: https://learn.microsoft.com/en-us/advertising/guides/handle-service-errors-exceptions?view=bingads-13
