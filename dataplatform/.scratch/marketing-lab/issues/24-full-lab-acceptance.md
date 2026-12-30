# Verify all provider mocks in one local deployment

Type: task
Label: wayfinder:task
Status: resolved
Blocked by: 20, 21, 22, 23, 25

## Question

From a clean environment, start all mocks with one command. Read native discovery, metadata, and the agreed reporting workflows for the same advertiser. Assert each provider's expected results and native encodings, not parity between totals. Tear down the whole lab with one command and verify the mock endpoints are gone. Keep this release check separate from the [enterprise benchmark](19-enterprise-report-benchmark.md).

## Answer

From a clean Floci 2.7.0 deployment, `bash local.sh deploy` succeeded, `node smoke.mjs` exercised all four native interfaces for Corner shop, and `bash local.sh destroy` removed the stack and dedicated emulator. Confirmed the old HTTP endpoint no longer listened and the lab-owned emulator containers and volumes were gone. No live vendor calls were made; see [`lab/README.md`](../../../lab/README.md) for reproduction and limits.
