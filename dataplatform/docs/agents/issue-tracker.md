# Issue tracker: Local Markdown

All paths are relative to `dataplatform/`.

## Conventions

- One feature per directory: `.scratch/<feature>/`.
- Specifications live in `spec.md` within the feature directory.
- Individual tickets live in `issues/NN-<slug>.md`, numbered from `01`.
- For implementation tickets, record triage state using `Status:` and the labels in [triage-labels.md](triage-labels.md).
- Append conversation history under `## Comments`.

## Publishing and fetching

Publish by creating files under the feature directory. Fetch by reading the referenced ticket file.

## Wayfinding operations

- Map: `.scratch/<effort>/map.md`.
- Children: individual files under the map's `issues/` directory.
- `Type:` research, prototype, grilling or task.
- Wayfinder tickets use `Status: open`, `Status: claimed` or `Status: resolved` instead of triage labels.
- Blocking: `Blocked by: NN, NN`. A ticket is unblocked when all listed tickets are resolved.
- Frontier: open, unblocked, unclaimed tickets, ordered by ticket number.
- Claim: save `Status: claimed` before starting work.
- Resolve: append `## Answer`, set `Status: resolved` and add a linked summary under `## Decisions so far` in the map.
