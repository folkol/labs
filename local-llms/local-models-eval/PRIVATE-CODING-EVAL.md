# Assisted local coding — experiment design

**Question:** Can I delegate non-trivial maintenance to a local model and get a working change with no more than two ordinary corrections, without telling it how to implement the fix?

[Runner, scoring and reproducibility](ASSISTED-EVAL.md)

## Workload

20 newly authored tickets in five `labs` projects (four per project, three languages), frozen at `b80f560c4bf2e9df5793a48bceb6fdbb8770fefb`. Tasks exercise debugging, new features, compatibility, data correctness and changes across files. The climate project gets a minimal runnable offline starter because the original was a fragment. A container contains only the relevant project and public fixtures, not the full checkout or subsequent history. The same 11 candidates get the same tasks and tools. SWE-bench and the short agent smoke tests remain separate.

Private tickets, three levels of feedback per requirement, tests, independent solutions and partial controls live outside Git. Existing code may be familiar to a model; this reduces exact-solution leakage, not all prior exposure. Retire a task once its request or solution becomes public. Freeze a new packet version rather than changing the workload between candidates.

## Protocol

Use the same native llama-server and shell/edit agent for every candidate. This is a proxy for a local interactive workflow, not a direct Pi benchmark. At handoff, grade the snapshot against held-out behavior and regression checks in a fresh container. Stop at success. Otherwise continue the same session with only the still-failing checks' user observations, then reproduction details, then implementation advice. Never reveal the grader output. No human merge-readiness decision or LLM judge gates the outcome.

The main result is the cumulative A+B+C count. For example, 9 A, 5 B, 3 C, 2 D and 1 F means **17/20 with ordinary help**, 19/20 including technical advice. A missed setup or infrastructure error is not an F. Show unscored counts and do not rank incomplete runs. Check handoff reasons, particularly caps, before attributing failures to reasoning. Compare paired outcomes on identical tickets. One ticket shifts the result five percentage points; a one-ticket lead is weak evidence. Wall time and tool traffic are diagnostics, not the target.

## Rollout

1. Run `calibrate` on all projects. The base must fail new checks, an independent implementation must pass, and an incomplete fix must fail. Review ambiguous cases before freezing the suite.
2. Pilot one task per language. Validate the adapters, feedback and isolation. Revision changes invalidate affected cells. The complete comparison is 220 sessions, each with one to four graded handoffs. Run one model at a time; replay cached results only when fingerprints match.
3. Keep all raw artifacts private. Publish only aggregate grades, conditions, coverage and limitations. A scripted reviewer cannot anticipate every question, and passing finite tests is not proof of maintainability. Optionally compare finalists in real Pi sessions on fresh jobs; do not combine those observations with the controlled score.
