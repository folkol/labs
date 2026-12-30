# How does Google Ads expose analytical data?

Type: research
Label: wayfinder:research
Status: resolved
Assignee: Matte

## Question

Document one active API version for Google Ads, client endpoint configuration, authentication, discovery, report requests, result shapes, limits, errors and paging or polling. Cover account through ad metadata and daily spend, impressions, clicks, conversions and value. Identify constraints on switching from a local endpoint to the real one.

## Answer

Pin REST `v26`: discover accessible accounts and manager descendants, then use paged GAQL `Search` for account-to-ad metadata and sparse daily performance per advertiser. No report polling is needed. A live switch requires OAuth, appropriate Cloud-project and Ads account access, and the correct manager login route; Google test accounts do not generate serving metrics.

Findings: `eb4244226687c5d61d8675e1dffbbd1dbc35aca9:dataplatform/research/google-ads.md`
