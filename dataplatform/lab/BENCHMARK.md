# Enterprise report benchmark

Measured through the HTTP API on Windows Docker Desktop 29.10.2 (Linux x86_64 engine, 24 CPUs visible to Docker, 15.31 GiB available to Docker), with Floci 2.7.0. The virtual preset targeted 1,000,000 journeys/day and exposed 1,200 accounts per ad provider; the Microsoft discovery run verified all 1,200 enterprise accounts. No history was pre-generated or stored.

The date range was 2026-10-01 through 2026-12-29 (90 complete UTC days). Ten sequential warm samples per row, measured client-side. p95 is the nearest-rank result, so at ten samples it is the slowest sample. Image pull, build, deploy and cold starts are excluded.

| Workload | Result | p50 | p95 |
| --- | --- | ---: | ---: |
| Google Ads daily ad performance, one page for one enterprise account | 2 rows | 5.2 ms | 6.5 ms |
| Google Ads, ten continuation requests on that report | 20 rows | 39.7 ms | 45.9 ms |
| Meta daily ad Insights, first and next page for one enterprise account | 4 rows | 7.8 ms | 9.4 ms |
| Microsoft daily ad report for one enterprise account, submit + two polls + ZIP | 696 rows, 63,571-byte ZIP | 19.5 ms | 34.2 ms |
| GA4 enterprise property daily acquisition by source/medium | 450 rows, 48,548-byte JSON | 8.4 ms | 9.0 ms |

Immediately after the run, `docker stats --no-stream` reported 6.2 MiB for the warm Lambda container and 78.1 MiB for Floci. These are point-in-time container measurements, not peaks. The tests do not measure simultaneous requests, full exports across 1,200 accounts, real vendor latency, or live compatibility. Small Google/Meta pages intentionally exercise paging and are not intended to match production throughput.

Reproduce after `bash local.sh deploy` with `node smoke.mjs && node benchmark.mjs`; set `BENCH_SAMPLES` to override the sample count.
