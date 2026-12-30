# Can representative reports serve the enterprise preset locally?

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 18, 24

## Question

After representative report paths and the enterprise workload have been implemented, measure report latency, memory and pagination cost at the [target scale](13-seed-sizing.md). Record the machine, workload shape, and measured results. Compare a bounded page and a larger report window without pre-generating the history. Do not equate the current one-account fixture with an enterprise benchmark.

## Answer

Ran the [local benchmark](../../../lab/BENCHMARK.md) against the 1,200-account enterprise preset through Floci HTTP ingress. The 90-day warm workloads measured 6.5 ms p95 for a Google Ads page, 45.9 ms for ten continuation requests, 9.4 ms for two Meta Insights pages, 34.2 ms for the Microsoft report workflow, and 9.0 ms for GA4 enterprise-property acquisition. These are sequential representative requests, not a simultaneous all-account export or live-vendor measurement.
