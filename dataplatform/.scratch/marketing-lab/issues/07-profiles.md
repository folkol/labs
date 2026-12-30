# How should CDK describe an advertiser?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 01

## Question

What is the smallest useful profile and override model for adding a small shop or a global enterprise? Decide scaling controls, markets, currencies, account hierarchy and the initial seeded mix.

## Answer

- Describe an advertiser in CDK with a stable ID, display name and preset, plus typed overrides. Omitted fields inherit from the preset. An explicit market list or provider account configuration replaces that part of the preset rather than merging with it. CDK rejects dangling references, such as an ad account pointing to a removed market.
- Scale activity with one input: expected customer journeys per day. Derive impressions, clicks, purchases and spend from the simulation rather than exposing independent targets. Activity volume is independent of ad account count.
- Declare markets explicitly. Ad accounts can serve several markets, and several accounts can serve one market. Keep reporting currency separate from market and leave cross-currency normalization downstream.
- Describe provider-native ad accounts directly. Add optional manager relationships where the provider's discovery requires them; do not model a common manager hierarchy. Every advertiser has a store; custom advertisers may opt out of individual ad providers or GA4.
- Seed three advertisers: a single-market small shop with one ad account per provider and all five sources for the smoke test; a regional retailer with multiple markets and an ad account serving more than one; and a global enterprise with multiple currencies and multiple ad accounts under a manager where supported. All defaults must be practical locally. [Default volumes and starting history](13-seed-sizing.md) remain a separate decision.

## Comments

- Enterprise design context: the largest advertisers may use thousands of ad accounts across hundreds of ad providers. Avoid baking the lab’s initial provider list or fixture sizes into the advertiser model as limits. This is not a requirement to emulate hundreds of providers or seed thousands of accounts in the default deployment.
