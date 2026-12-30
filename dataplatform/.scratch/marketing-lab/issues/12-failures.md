# Which operational failures should consumers encounter?

Type: grilling
Label: wayfinder:grilling
Status: resolved
Blocked by: 08

## Question

Which provider-specific limits, delays, authentication failures and transient errors should be normal or explicitly triggered, and how should a developer reproduce them?

## Answer

- Happy path only for the first release. Keep normal native behavior such as empty results, late-arriving data, and Microsoft reports that are pending before they succeed. Keep the ordinary request and access checks already agreed in the [provider contracts](08-contracts.md).
- Do not add fault injection, a chaos monkey, scripted failure scenarios, or production quota simulation. Revisit fault coverage when a downstream lab needs to exercise recovery.
