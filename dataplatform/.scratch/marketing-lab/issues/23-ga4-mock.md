# Add the Google Analytics 4 mock

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 17

## Question

Implement the [agreed GA4 contract](08-contracts.md). Verify property discovery, metadata and compatibility checks, and paged Core acquisition, attribution and ecommerce reports over HTTP. Keep the mock startable and removable with the lab.

## Answer

Implemented [`ga.rs`](../../../lab/handler/src/ga.rs). The HTTP smoke test discovers properties over the Admin API, checks Data API metadata and compatibility, and follows offset paging for acquisition, attribution, daily ecommerce and item reports. The local subset does not support arbitrary filters or every field combination.
