# How does Meta Marketing API expose analytical data?

Type: research
Label: wayfinder:research
Status: resolved
Assignee: Matte

## Question

Document one active API version for Meta Marketing API, client endpoint configuration, authentication, discovery, report requests, result shapes, limits, errors and paging or polling. Cover account through ad metadata and daily spend, impressions, clicks, conversions and value. Identify constraints on switching from a local endpoint to the real one.

## Answer

Pin Meta Marketing API `v27.0`. Mirror account-to-ad discovery and account-local daily Insights, including typed purchase counts and values, cursor paging, and async report polling. Keep the Graph origin and credentials configurable; production still requires `ads_read`, real account access, and handling for attribution and quotas.

`caa107874193735a92fa0a00bcc363bc09fbf594:dataplatform/research/meta-ads.md`
