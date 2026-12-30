# Generate seasonal and economic activity across provider mocks

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 18

## Question

Implement the [realism rules](18-simulation-realism.md) in the shared on-demand generator. Use deterministic inputs and avoid durable state or per-customer simulation unless needed. Integrate with native provider reports without adding common campaign IDs or a normalized interface for consumers.

## Checks

Use representative reports for a marketer plausibility check. The checks below are signals of realism, not requirements to reproduce actual markets or individual behavior.

- A fixed promotion lifts activity on participating channels, without identical timing or magnitude on each.
- An economic downturn changes demand and ad spend for a sensitive preset more than for a resilient one.
- Organic/direct traffic and quiet or sparse periods occur without requiring paid-ad counterparts.
- Fixed inputs, dates and as-of time give repeatable results. Targeted fixtures show native attribution and late changes; no cross-provider total parity is required.

## Answer

Implemented the [shared model](../../../lab/handler/src/model.rs) and [configurable profiles](../../../lab/profiles.json). The model derives report data from seed, profile, date and as-of time. It covers promotions, varying economic sensitivity, quiet ads, paid/organic/direct activity, and delayed credit without simulating or storing individual journeys. Unit checks cover promo lift, sensitivity, aggregate consistency, and distinct session and event attribution; the HTTP smoke test checks repeatability and provider representations. The fixtures are synthetic and were not independently reviewed by a marketer.
