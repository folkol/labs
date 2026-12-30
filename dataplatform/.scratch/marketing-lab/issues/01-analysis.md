# What must an analyst be able to reconcile?

Type: grilling
Label: wayfinder:grilling
Status: resolved

## Question

Which concrete analyses, dimensions, metrics, grains and lookback windows must work across all five sources? Walk through a campaign spanning multiple providers and a refunded purchase. What must agree, and what can legitimately differ?

## Answer

- Deliver provider mocks and a store backed by shared simulated customer journeys. Provider reports are projections of those journeys, not independently fabricated totals. The store is ground truth for purchases and refunds; provider reporting may differ because of attribution, reporting dates, or whether refunds are reflected.
- Smoke-test that consumers can read all five sources for the same advertiser. A representative scenario is a Meta click followed by a Google click and a GA4-observed $100 purchase, with a $30 partial refund two days later. The store records one order and the refund ($70 net of refunds); provider reporting need not match the store or each other. No analyst-facing journey trace or reconciliation workflow is required.
- Supply daily native reporting for later analysis: ad spend, impressions, clicks, and attributed purchases and value where supported; GA4 sessions, purchases and purchase revenue; and store orders and refunds. Preserve cross-platform campaign relationships in the simulated data, with provider-native drilldown to platform campaigns and ads. Do not require all metrics at every grain or every store order to map to a campaign.
- Leave cross-provider joins, normalization (including currency and metric semantics), sums such as clicks or spend by cross-platform campaign, and analysis-specific lookback windows to downstream data platform labs. Provider reporting behaviour and the span of simulated history are still emulator design decisions.
