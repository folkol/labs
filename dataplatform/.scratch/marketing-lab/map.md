# Marketing Data Platform Lab — simulated sources

Label: wayfinder:map

## Destination

Deliver a working lab that one CDK app can deploy and destroy locally. An analyst can read Google Ads, Meta Ads, Microsoft Advertising, GA4 and store data for the same simulated businesses and explain discrepancies against actual orders and refunds.

## Notes

- Execution is explicitly in scope. Work one decision per session, then chart implementation and acceptance tasks as their prerequisites settle. Consult [the glossary](../../CONTEXT.md), `/grilling` and `/domain-modeling` for decisions, `/research` for external facts.
- TypeScript for CDK; Rust for everything else. Design for AWS. Start with free local emulation; if infeasible, discuss real AWS rather than paying for an emulator. Never incur AWS costs without approval.
- Seed several different advertisers. Make adding businesses via CDK easy, from small shops to global enterprises. Run in real time with history available immediately. Repeatability is desirable, not required.
- Shared customer journeys drive cross-platform campaigns, attribution and store transactions. Model realistic operational problems as well as differences in measured performance.
- Aim for consumers to switch endpoints and credentials without rewriting integrations. Follow primary docs for one active version per provider, best effort. Limit coverage to analytical reads: discovery, metadata down to ads, performance and necessary reporting operations.

## Decisions so far

## Not yet specified

- How advertiser profiles and reporting requirements translate to realistic volumes, seasonal patterns, cross-channel behaviour and costs of generating history.
- How to generate and retain the shared activity, project it into each service, and verify reconciliation as time advances.
- Concrete Rust service boundaries, CDK resources, implementation sequence and acceptance checks once the contracts and runtime are understood.

## Out of scope

- Downstream data platform implementations and comparative benchmarks; this effort supplies their inputs.
- Campaign management, complete vendor feature parity, multiple API versions and mandatory live vendor testing.
- Frozen or accelerated clocks, paid emulators and running AWS benchmarks in this iteration.
