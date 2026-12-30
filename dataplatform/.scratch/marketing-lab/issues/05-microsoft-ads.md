# How does Microsoft Advertising expose analytical data?

Type: research
Label: wayfinder:research
Status: resolved
Assignee: Matte

## Question

Document one active API version for Microsoft Advertising, client endpoint configuration, authentication, discovery, report requests, result shapes, limits, errors and paging or polling. Cover account through ad metadata and daily spend, impressions, clicks, conversions and value. Identify constraints on switching from a local endpoint to the real one.

## Answer

Microsoft Advertising REST v13 uses separate Customer Management, Campaign Management and Reporting endpoints. Discover user-accessible accounts with numbered paging, then traverse campaigns, ad groups and ads. Daily performance is an asynchronous submit/poll job with an expiring ZIP/CSV URL; use qualified conversions and reported revenue for value. Switching to production also requires delegated OAuth, a production developer token and rediscovery of authorized manager/account IDs.

Findings: `c8496abaee770687b596bd938538229f79bbd818:dataplatform/research/microsoft-ads.md`.
