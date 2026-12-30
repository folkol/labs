# What makes generated activity realistic enough?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 17

## Question

Choose the seasonal patterns, cross-channel relationships and attribution differences that the default presets should exhibit. Specify observable examples and invariants without requiring individual customer journeys, matching vendor totals across sources, or adding downstream analytics.

## Answer

- The realism bar is that an experienced marketer looking at representative reports would find the data plausible. Use the simplest model that passes that check; do not aim for exact economic, behavioral, or attribution fidelity. The platform APIs should still match their agreed native contracts.

- Use weekday/weekend variation and shared promotional periods for participating channels, with different advertiser baselines and channel responses. Do not require country-specific holiday calendars or calibration to named brands for the first release.
- Model economic conditions as reproducible inputs. A downturn can reduce product demand and ad spend, but sensitivity varies by advertiser or product category; allow lag and shifts between channels rather than imposing a uniform drop. A live economic feed or an exact reconstruction is not a first-release requirement.
- Let shared campaign activity create related but distinct report patterns across channels. Include direct or organic activity with no paid-ad counterpart. Preserve native provider behavior, and do not invent provider fields or require totals to reconcile. Consult primary sources where needed to improve assumptions, not to promise exact market fidelity.
- Verify observable behavior with fixed fixtures: promotional lift, different downturn sensitivity, quiet or sparse periods, repeatability, and targeted native attribution and late changes. No exact cross-provider totals or individual customer records are required. The [shared generation task](25-generate-shared-activity.md) carries this into implementation.
