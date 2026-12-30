# How should the lab generate and retain shared activity as time advances?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 10, 14

## Question

Given [virtual seeded history](13-seed-sizing.md), decide how historical and live time windows use the same generator, how report as-of time controls availability and corrections, and how to produce stable native pages and aggregates without enumerating all enterprise journeys. Decide what limited state, if any, must survive restart. Use the [agreed journey semantics](10-journeys.md) rather than adding reconciliation.

## Answer

- Use one deterministic, on-demand generator for history and live time. Derive activity from the seed, advertiser configuration and event time. At request time, use an as-of time to determine what has occurred and what the provider can report, including delayed observations and corrections. No scheduled generator or restart catch-up.
- Honor native paging and report-job behavior. Keep ordering stable without inventing snapshot tokens or promising snapshot isolation for live reads. A Microsoft report job returns a fixed result for that job.
- Compute only the requested slices and grains. Avoid enumerating entire enterprise histories for ordinary queries. Generate reports as if they arose from shared customer journeys. An explicit per-customer journey simulation is optional: deterministic aggregate or cohort generation is acceptable if it yields coherent native results and plausible cross-source relationships.
- No durable application state for the first release. Generate data on demand; if a native workflow needs a transient handle or result, it need not survive restart. Revisit persistence if the required native behavior cannot be achieved without it. The Floci persistence probe demonstrated capability, not a requirement to use it.
