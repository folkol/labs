# Can the lab serve its first native report from virtual activity?

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 08, 14, 15

## Question

Build the first deployable slice: Google Ads REST account discovery and one paged daily GAQL report for a seeded advertiser. Use the validated local CDK path. Generate a small deterministic fixture on demand with no durable application state. Produce results consistent with plausible customer activity; do not require explicit per-customer journeys. This is a first slice, not the full [native contract](08-contracts.md).

## Checks

- One local deploy command and one teardown command manage the application stack.
- An HTTP client discovers the account and reads more than one page of a bounded daily report with native IDs and metric encodings.
- For fixed inputs and as-of time, the result is unchanged by request order or restart. No generated activity is persisted.
- Record what this establishes for adding other ad report grains and providers, and what remains unmeasured at enterprise volume.

## Answer

- Implemented the slice in [`lab/`](../../../lab/README.md): one TypeScript CDK app with API Gateway HTTP API and a Rust Lambda, no data store. The fixture serves Google Ads REST v26 account discovery and one bounded campaign/day GAQL query with deterministic rows, native metric encodings, and continuation tokens.
- Fresh `bash local.sh deploy`, the Rust paging test, and the HTTP smoke test passed on Floci 2.7.0. HTTP discovery returned one account; the fixed December 25–27, 2026 query returned two pages. Repeating the query after paging returned the same first page. Restarted the ephemeral emulator and redeployed the previously built asset; the same date range returned identical rows. `bash local.sh destroy` succeeded and the temporary emulator was stopped.
- This establishes a reusable CDK/Rust ingress path and a native report paging example. Manager traversal, other grains and providers, cross-source coherence, and enterprise-scale report costs were not tested.
