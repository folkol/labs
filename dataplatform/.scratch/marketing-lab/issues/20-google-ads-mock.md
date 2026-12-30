# Complete the Google Ads mock

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 17

## Question

Extend the existing slice to the [agreed Google Ads contract](08-contracts.md). Verify manager discovery, native account-to-ad metadata, and paged daily reports at supported grains over HTTP. Keep the fixture deterministic and the mock startable and removable with the lab.

## Answer

Implemented the local Google Ads REST mock in [`google.rs`](../../../lab/handler/src/google.rs). The HTTP smoke test traverses a manager, checks native resource names, and pages daily reports at customer, campaign, ad group and ad grains. GAQL support is limited to the documented lab subset.
