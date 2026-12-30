# Add the Meta Marketing API mock

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 17

## Question

Implement the [agreed Meta contract](08-contracts.md). Verify native account and metadata discovery and synchronous, cursor-paged daily Insights at supported grains over HTTP. Keep the mock startable and removable with the lab.

## Answer

Implemented [`meta.rs`](../../../lab/handler/src/meta.rs). The HTTP smoke test follows real `paging.next` links for local account discovery and synchronous Insights, checks campaign/ad set/ad edges and the four daily levels, and verifies that web purchase counts and values use the same named action type.
