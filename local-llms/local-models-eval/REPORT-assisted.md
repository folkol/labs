# Assisted coding — Windows, December 25–26, 2026

**Glimmer and Mistral Nano finished all 20 tasks with ordinary user feedback.** Glimmer solved 16 independently and Nano solved 14. Nano finished 19 with at most one correction, versus 18 for Glimmer. Inkling finished 19 with up to two corrections. For a first local coding trial I’d start with Glimmer, then try Nano on the same work in Pi. This measures a controlled shell/edit agent, not Pi itself.

## Results

The primary score is **A+B+C**: tasks solved before the user gives implementation advice. The five grade columns are mutually exclusive. A = independent, B = after one observation, C = after a concrete reproduction, D = only after technical guidance, F = unresolved. Each row covers the same 20 tasks. The runner stops at the first passing patch.

| Model | A | B | C | D | F | Ordinary help | Through D | Median seconds | Limited rounds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| muse-glimmer-1.5-30b | 16 | 2 | 2 | 0 | 0 | 20/20 | 20/20 | 56 | 0/26 |
| mistral-5-nano-95b-a7b | 14 | 5 | 1 | 0 | 0 | 20/20 | 20/20 | 65 | 0/27 |
| inkling-2-mini | 9 | 7 | 3 | 0 | 1 | 19/20 | 19/20 | 58 | 0/36 |
| qwen3.8-27b | 8 | 5 | 5 | 0 | 2 | 18/20 | 18/20 | 245 | 1/41 |
| ornith-1.5-35b-a3b | 2 | 2 | 10 | 2 | 4 | 14/20 | 16/20 | 332 | 23/60 |
| qwen4-35b-a3b | 9 | 2 | 2 | 0 | 7 | 13/20 | 13/20 | 73 | 10/47 |
| gemma-4-26b-a4b | 6 | 4 | 3 | 1 | 6 | 13/20 | 14/20 | 304 | 23/51 |
| tiel-coder-35b-a3b | 6 | 3 | 3 | 2 | 6 | 12/20 | 14/20 | 164 | 10/53 |
| minicpm5-15b-a2.5b | 4 | 6 | 1 | 0 | 9 | 11/20 | 11/20 | 216 | 24/55 |
| nanbeige4.3-3b | 3 | 3 | 2 | 1 | 11 | 8/20 | 9/20 | 968 | 41/63 |
| nemotron-labs-cascade-3-30b-a3b | 0 | 0 | 0 | 0 | 20 | 0/20 | 0/20 | 337 | 80/80 |

Median seconds sums the recorded rounds of each session, including grading, then takes the median across all 20 sessions, failures included. It excludes model loading, initial workspace setup and interrupted attempts. Time is not scored. Limited rounds ended at the turn or output limit instead of a voluntary handoff; the grader still evaluated the current patch.

## What the corrections changed

- Across 220 sessions, 77 passed independently, 39 more after an observation and 32 more after a reproduction. That’s **148/220** with ordinary feedback. Implementation advice rescued another six. The remaining 66 did not pass.
- Ornith passed all five [smoke tests](README.md#agent-tests), but only four repository tasks with at most one correction. Ten more passed after a concrete reproduction. Short-task speed and tool use alone did not predict the effort required here.
- Nemotron hit the 60-turn watchdog in every round and ended 17 sessions with no source changes. Its zero measures a failure of this model and agent configuration together. Investigate the interaction loop before drawing conclusions about the model’s coding ability.

## Scope and checks

RTX 5090, Windows, llama-server b13638, requested low reasoning effort, 32K context, temperature 0.6, top-p 0.95 and seed 42. This is a separate run, not a low-versus-high comparison. The simulated user chooses prewritten feedback from failing checks. No human or LLM judge decides a grade.

The 20 private tasks cover five frozen projects across Python, Rust and C#. All 20 baselines failed new checks, 20 reference changes passed and 20 incomplete changes failed. These controls check that the grader discriminates those cases, not that it accepts every valid solution. The tasks and controls were authored together, not independently audited.

Three matching pilot sessions were reused. Two interruptions (a source snapshot size limit and a grader HTTP error) were retried, not counted as failures. All 220 final cache entries were verified against their recorded rounds. No sessions remain unscored. One task changes a model’s rate by five percentage points. Treat close results as a shortlist, not a reliable ordering across other projects or agents.

[Protocol and commands](ASSISTED-EVAL.md) · [Experiment design](PRIVATE-CODING-EVAL.md) · [Windows suite](README.md)
