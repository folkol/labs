# Marketing Data Platform Lab — simulated sources

Label: wayfinder:map

## Destination

Deliver working Google Ads, Meta Ads, Microsoft Advertising and GA4 emulations that one CDK app can deploy and destroy locally. Consumers can read native reports for the same simulated businesses, generated as if they came from shared customer journeys that include store orders and refunds.

## Notes

- Execution is explicitly in scope. Work one decision per session, then chart implementation and acceptance tasks as their prerequisites settle. Consult [the glossary](../../GLOSSARY.md), `/grilling` and `/domain-modeling` for decisions, `/research` for external facts.
- TypeScript for CDK; Rust for everything else. Design for AWS. Start with free local emulation; if infeasible, discuss real AWS rather than paying for an emulator. Never incur AWS costs without approval.
- Seed several different advertisers. Make adding businesses via CDK easy, from small shops to global enterprises. Run in real time with history available immediately. Repeatability is desirable, not required.
- Generate coherent cross-platform campaign, attribution and transaction data as if it came from shared customer journeys. Explicit per-customer simulation is optional. Model realistic operational problems as well as differences in measured performance.
- Aim for consumers to switch endpoints and credentials without rewriting integrations. Follow primary docs for one active version per provider, best effort. Limit coverage to analytical reads: discovery, metadata down to ads, performance and necessary reporting operations.

## Decisions so far

- [What must an analyst be able to reconcile?](issues/01-analysis.md) — Ship native reads backed by shared journeys and smoke-test a purchase and partial refund across the sources; leave reconciliation and normalization to downstream labs.
- [Which AWS emulation options are actually free?](issues/02-local-aws.md) — Try MIT-licensed, accountless Floci first; verify CDK deploy/destroy, Rust HTTP ingress and persistence across restart. LocalStack Hobby gates CDK assets, HTTP API v2 and persistence behind paid plans.
- [How does Google Ads expose analytical data?](issues/03-google-ads.md) — Pin REST `v26`: discover accounts and use paged GAQL `Search` for account-to-ad metadata and sparse daily advertiser metrics, without polling. Live serving data requires OAuth, production project access and the right account permissions.
- [How does Meta Marketing API expose analytical data?](issues/04-meta-ads.md) — Research identifies `v27.0` account-to-ad discovery, cursor-paged daily Insights, and sync and async workflows; see the provider contract decision for the first-release scope.
- [How does Microsoft Advertising expose analytical data?](issues/05-microsoft-ads.md) — Pin REST v13 for paged account discovery, campaign-to-ad reads, and daily submit/poll ZIP/CSV reports. Live access requires delegated OAuth, a production developer token, and rediscovered manager/account IDs.
- [How does Google Analytics 4 Data API expose analytical data?](issues/06-ga4.md) — Pin `v1beta` REST/JSON for synchronous, offset-paged Core reports with property metadata and compatibility checks. Keep session, key-event, and ecommerce grains distinct; property discovery uses the separate Admin API.
- [How should CDK describe an advertiser?](issues/07-profiles.md) — Use presets with typed overrides; keep journey volume, markets and provider account structure independent. Seed a small shop, a regional retailer and a global enterprise.
- [Which provider operations must the lab support?](issues/08-contracts.md) — Ship native daily ad report grains, sync Meta Insights, Microsoft ZIP/CSV jobs, and GA4 acquisition, attribution and ecommerce. Keep discovery and access checks native and live setup configurable.

- [Which local deployment can stand in for AWS?](issues/09-runtime.md) — Try Floci with one CDK app and one application stack, one command each for deploy and destroy, and verified persistence across restart.
- [How should one customer journey appear across all five sources?](issues/10-journeys.md) — Simulate shared activity with lossy source observations and minimal native attribution; test late changes and provider-specific results without reconciling them.

- [How should the store expose ground truth?](issues/11-store.md) — No store API or provider extensions. The later virtual-history decision supersedes direct database inspection.

- [Which operational failures should consumers encounter?](issues/12-failures.md) — Happy path only for the first release; keep normal provider lifecycle behavior, with no fault injection or chaos testing.

- [Can Floci deploy, restart and destroy the minimal Rust stack?](issues/14-floci-probe.md) — Verified local CDK asset publication, HTTP-to-Rust invocation, DynamoDB persistence across restart, and clean teardown and redeploy.

- [How much activity and starting history should the lab seed?](issues/13-seed-sizing.md) — Generate 90 days on demand from seed and time; target 100, 10,000 and 1 million daily journeys across the three presets, pending report-serving measurements.

- [How should the lab generate and retain shared activity as time advances?](issues/15-activity-lifecycle.md) — Use one on-demand generator for history and live reports, preserve native paging and jobs, and start without durable application state.

- [Can the lab serve its first native report from virtual activity?](issues/16-first-provider-slice.md) — Verified local Google Ads account discovery and a deterministic, paged campaign report from the deployable Rust/CDK slice.

- [How should the full lab be structured and verified?](issues/17-full-lab-design.md) — Each provider owns its native protocol over shared generated activity. One command starts all mocks and one tears them down; topology and build order are flexible.

- [What makes generated activity realistic enough?](issues/18-simulation-realism.md) — Aim for reports an experienced marketer would find plausible. Model promotions, seasonality and economic conditions simply; test representative behaviors, not exact totals.

- [Can representative reports serve the enterprise preset locally?](issues/19-enterprise-report-benchmark.md) — Measured representative warm HTTP reports at the 1,200-account preset. Concurrency and all-account exports were not measured.
- [Complete the Google Ads mock](issues/20-google-ads-mock.md) — Verified manager discovery and metadata and paged daily reports at native grains.
- [Add the Meta Marketing API mock](issues/21-meta-mock.md) — Verified cursor-paged discovery and synchronous Insights.
- [Add the Microsoft Advertising mock](issues/22-microsoft-mock.md) — Verified native discovery and submit, poll and ZIP/CSV download.
- [Add the Google Analytics 4 mock](issues/23-ga4-mock.md) — Verified Admin discovery and offset-paged Core acquisition, attribution and ecommerce reports.
- [Verify all provider mocks in one local deployment](issues/24-full-lab-acceptance.md) — Passed clean deploy, four-provider HTTP smoke test and complete local teardown.
- [Generate seasonal and economic activity across provider mocks](issues/25-generate-shared-activity.md) — The stateless generator supplies shared, configurable activity with seasonal, economic, and provider-specific effects.

## Not yet specified

- Nothing blocks the stated local release. The native subsets, known limits, and optional follow-up measurements are documented in the [lab README](../../lab/README.md) and [benchmark](../../lab/BENCHMARK.md).

## Out of scope

- Downstream data platform implementations, comparative benchmarks, analyst-facing journey traces and reconciliation workflows, and cross-provider normalization and totals; this effort supplies their inputs.
- Campaign management, complete vendor feature parity, multiple API versions and mandatory live vendor testing.
- Frozen or accelerated clocks, paid emulators and running AWS benchmarks in this iteration.
