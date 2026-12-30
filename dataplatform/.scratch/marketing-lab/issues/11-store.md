# How should the store expose ground truth?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 10

## Question

Which read-only resources, identifiers, timestamps and monetary semantics should expose orders and refunds to downstream consumers without exposing hidden simulation internals or adding a reconciliation workflow?

## Answer

Direct database inspection below was superseded by the [virtual-history decision](13-seed-sizing.md). Orders and refunds remain simulated inputs, but neither a database inspection path nor a store API is required.

- Inspect simulated store orders and refunds through direct, read-only database access for now. Do not promise a public schema, incremental feed, or store API. Defer the physical data model to implementation.
- Simulated journeys drive the underlying activity. Each provider API exposes only what its real counterpart exposes, using the native request and response shapes and reporting semantics. Do not add a generic order or refund feed to a provider API or expose internal journey data to make reconciliation easier.
