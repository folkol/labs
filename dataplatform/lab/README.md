# Marketing API lab

From `lab/`, with Docker Desktop running, Node/npm, Bash and curl:

```bash
bash local.sh deploy
node smoke.mjs
node benchmark.mjs          # optional, 10 warm samples per workload
bash local.sh destroy
```

Deploy starts Floci, builds and tests the Rust handler, and deploys a single TypeScript CDK stack. Destroy removes the stack and stops the dedicated emulator. Everything runs locally; initial builds download public images and dependencies. No generated activity is persisted. The local Microsoft mock keeps report jobs in memory, so they expire and do not survive restart or a cold Lambda replacement.

The API Gateway origin is printed using the API ID in `outputs.json`:

```bash
api=$(node -p 'require("./outputs.json").MarketingLab.ApiId')
base="http://$api.execute-api.localhost.localstack.cloud:14566"
curl -fsS -H 'Authorization: Bearer local-google-ads' "$base/v26/customers:listAccessibleCustomers"
curl -fsS -H 'Authorization: Bearer local-meta' "$base/v27.0/me/adaccounts"
curl -fsS -H 'Authorization: Bearer local-ga4' "$base/v1beta/accountSummaries"
curl -fsS -X POST -H 'Authorization: Bearer local-microsoft' -H 'DeveloperToken: local-developer-token' \
  -H 'Content-Type: application/json' --data '{}' "$base/CustomerManagement/v13/User/Query"
```

[`smoke.mjs`](smoke.mjs) and [`http.mjs`](http.mjs) have complete native request examples, including following pages and downloading a report. `LAB_ORIGIN` overrides the origin in those scripts. Point each client-side service base at the same local origin; Microsoft management and reporting and GA4 Admin and Data keep their distinct paths and operation names.

| Mock | Supported analytical reads |
| --- | --- |
| Google Ads REST v26 | Accessible roots and manager children; customer/campaign/ad group/ad metadata; paged daily GAQL at those grains, with selected fields and bounded date predicates |
| Meta Marketing API v27.0 | Account discovery and campaign/ad set/ad edges; synchronous daily cursor-paged Insights at account/campaign/ad set/ad grain and typed web purchases |
| Microsoft Advertising REST v13 | User, account, campaign, ad group and ad discovery; daily account/campaign/ad group/ad reports through submit, poll and ZIP/CSV download |
| GA4 Admin and Data REST v1beta | Account/property summaries, metadata, compatibility, offset-paged Core session acquisition, event attribution, ecommerce totals and item reports |

## Profiles and generated activity

[`profiles.json`](profiles.json) contains the small shop, regional retailer, and virtual enterprise. Add rows or modify their journey targets, markets, reporting currencies, and account counts. Keep each numeric `id` stable; native fixture IDs derive from it. `providerAccounts` optionally overrides counts by `google`, `meta`, or `microsoft` (zero disables that provider); `ga4: false` disables the profile's GA4 property. The enterprise ships with 1,200 accounts per ad provider and a target of one million journeys/day. To change the default seed (42), run `LAB_SEED=123 bash local.sh deploy`.

The preceding 90 complete UTC days are available on demand. The data model uses weekday variation, promotions, a reproducible economic cycle, different sensitivities, and paid/organic/direct activity. Attribution and observations vary by provider and recent dates can change as observations become reportable. No per-person journeys, store API, materialized ledger, or cross-provider reconciliation are supplied.

## Compatibility limits

This is the documented analytical subset, not a general GAQL engine or a full vendor clone. Examples use complete UTC days, a single bounded window and known fields. Google and Meta intentionally use very small pages for the lab. Microsoft report requests use one authorized account per job and bounded daily CSV; GA4 does not implement arbitrary filters or every field combination. Local tokens and sample IDs are not valid in production. Changing to live requires real credentials and permissions, provider service origins that can be configured independently, and rediscovered IDs. No live vendor calls or chaos/failure injection were used.

See the [local benchmark](BENCHMARK.md) for what was measured and what was not.
