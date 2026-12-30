# How much activity and starting history should the lab seed?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 09, 10, 14

## Question

For the [seeded advertiser profiles](07-profiles.md), choose the expected daily customer journeys and the amount of history available on first use. What startup time and local storage budget should those defaults fit? Use measured generation and storage costs on the chosen local runtime to justify the defaults.

## Answer

- Make 90 days available on first use. Generate activity algorithmically from the seed, advertiser configuration and time instead of precomputing or storing every journey. For fixed inputs and an as-of time, query order must not change the result. Provider views can change as observations become reportable or are corrected.
- Initial configurable workload targets: about 100 journeys/day for the small shop, 10,000 for the regional retailer, and 1 million for the global enterprise. These are synthetic targets, not estimates of real advertisers or measured capacity. A normal report should not have to enumerate the entire enterprise history to return one page.
- Do not require direct database inspection or a materialized store fixture. Orders and refunds remain part of the underlying simulation. This supersedes the [earlier inspection approach](11-store.md).
- Drop the bulk seed startup and storage budgets. Measure report-serving cost after implementing the generator; no performance results are claimed yet.
