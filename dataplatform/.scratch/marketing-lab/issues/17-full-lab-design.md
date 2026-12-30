# How should the full lab be structured and verified?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 16

## Question

Decide the Rust module seams, CDK deployment topology, implementation sequence, and acceptance checks for adding the rest of the [native provider contracts](08-contracts.md) to the [first deployable slice](16-first-provider-slice.md). Preserve one-command local deployment and teardown, generated-on-demand activity, and provider-native behavior.

## Answer

- Give each provider mock ownership of its native requests, response encodings, discovery, paging and reporting workflows. Share advertiser configuration and deterministic activity generation behind the provider modules, not a public normalized report format.
- Require one command to start the full lab and one to tear it down. Each provider must be usable as a distinct native API mock. Whether mocks share a Lambda, HTTP ingress or stack is an implementation choice, not a release requirement. Keep the existing no-durable-state decision.
- No required build order among the [Google Ads](20-google-ads-mock.md), [Meta](21-meta-mock.md), [Microsoft Advertising](22-microsoft-mock.md) and [GA4](23-ga4-mock.md) mocks. Test each over HTTP as it lands.
- [Acceptance](24-full-lab-acceptance.md): deploy cleanly, read the agreed native workflows from all four mocks for the same advertiser, verify native shapes and source-specific results, and tear down cleanly. Do not require providers' totals to match. Keep [enterprise benchmarking](19-enterprise-report-benchmark.md) separate.
