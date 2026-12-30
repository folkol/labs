# Marketing lab: first Google Ads slice

From `lab/`, start the local emulator (Docker Desktop, Node/npm and Bash required):

```bash
MSYS_NO_PATHCONV=1 docker run --rm -d --name dataplatform-floci-slice \
  -p 127.0.0.1:14566:4566 -v /var/run/docker.sock:/var/run/docker.sock floci/floci:2.7.0
curl -fsS --retry 8 --retry-all-errors http://127.0.0.1:14566/_floci/health
bash local.sh deploy
node smoke.mjs
bash local.sh destroy
docker stop dataplatform-floci-slice
```

The Rust Lambda serves REST v26 `customers:listAccessibleCustomers` and one `googleAds:search` campaign query for the preceding 90 complete UTC days. See [`smoke.mjs`](smoke.mjs) for the exact query and bearer header. The emulator deliberately caps pages at two rows to exercise continuation tokens. `START_DATE` / `END_DATE` can fix the smoke test's three-day window when comparing runs.

This first slice generates deterministic campaign-day metrics on demand for a single fixture account. It does not persist activity, simulate individual journeys, or implement arbitrary GAQL, manager traversal, other report grains, or other providers. Restarting the in-memory emulator requires redeploying its infrastructure; the same completed-day report is regenerated afterward.
