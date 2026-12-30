# How should one customer journey appear across all five sources?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 01, 07, 08

## Question

Decide identity, chronology, attribution windows, tracking loss, late corrections and store truth using a multi-touch purchase and refund. Which discrepancies should be testable?

## Answer

- Generate shared customer activity with stable internal identity, but do not expose a universal customer or journey ID in the emulated APIs. Each source observes only the events and links it could normally see. For example, clearing cookies can split observed identity or make an observed purchase unattributable without changing what happened at the store.
- Keep event occurrence separate from when each source can report it. Use each source’s documented reporting-date and time-zone rules. The store records an order and a later partial refund separately; a refund does not rewrite the original order or automatically subtract from an ad platform’s reported conversion value.
- Implement the smallest documented attribution behavior for each provider where applicable, such as a supported last-click mode and its native lookback rules. Do not invent a shared attribution model or fallback, and do not claim to reproduce proprietary models. Keep GA4 session acquisition distinct from key-event attribution. Multiple providers may claim credit for the same purchase; do not normalize or deduplicate across providers.
- A previously read date can change because of data latency, corrections, duplicate signals, or newly available attribution. Count and deduplicate within a source according to its documented behavior. A delayed signal can appear on a subsequent read; a permanently lost observation does not appear just because the consumer retries.
- Use the Meta click, Google click, $100 purchase and $30 partial refund as fixture inputs, not a prescribed allocation of credit. Assert the native result for each source based on its observations and rules, and verify that all five sources can be read for the same advertiser. No cross-provider reconciliation, analyst-facing journey trace, or extra analysis in the lab.
