# Add the Microsoft Advertising mock

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 17

## Question

Implement the [agreed Microsoft contract](08-contracts.md). Verify native account and metadata discovery, daily report submission and polling, and ZIP/CSV download over HTTP. Do not require durable job state; keep the mock startable and removable with the lab.

## Answer

Implemented [`microsoft.rs`](../../../lab/handler/src/microsoft.rs). The HTTP smoke test discovers accounts and ad objects, submits all four daily report grains, polls through Pending and Success, and reads actual ZIP/CSV downloads without forwarding credentials. Report handles and results are transient in-process state.
