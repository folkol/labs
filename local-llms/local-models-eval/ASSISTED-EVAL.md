# Assisted Coding Eval

This opt-in suite asks whether a local model can finish a repository task after ordinary user feedback. It is separate from the short [agent smoke tests](EVAL-GUIDE.md#agent-tests), SWE-bench and the default end-to-end runs. No human, cloud model or judge is needed during a run. It measures **this runner + model**, not Pi itself: a small OpenAI-compatible client offers shell and exact-text edit tools in a disposable project checkout. Using the same tools for all candidates keeps the comparison controlled.

[Windows results: 220 sessions, December 25–26, 2026](REPORT-assisted.md) · [Experiment design](PRIVATE-CODING-EVAL.md)

## Run locally

Use native Windows Python with `uv`, Git, Docker Desktop in Linux container mode and your existing llama-server binary and GGUFs. Run in this directory. The private pack lives in `~/.local-coding-eval/v1/` outside Git. This is a trusted local input, not a public download. Back it up privately. A Git clone alone does not include tickets or answers.

```bash
# Validate the base project, independently written reference and incomplete fix for each ticket.
uv run assisted_eval.py calibrate

# Pilot: three languages, one candidate.
uv run assisted_eval.py run --models ornith-1.5-35b-a3b --tickets E1 R2 I2

# All 20 tickets, all models in config.yaml. Rerun the same command after an interruption.
uv run assisted_eval.py run
uv run assisted_eval.py report
```

The default executable is `.bin/b13638/llama-server.exe`. Pass `--llama PATH` to override. On Linux also pass `--config config-linux.yaml`. `--models` and `--tickets` accept space-separated lists. Omit either for all. `prepare` just checks the unchanged baselines. Missing project images are built on demand, including dependencies; the initial build needs network access and free disk space. `--rebuild` rebuilds from the private build recipe. Never point `--pack` at an untrusted folder: its build script runs on the host. A changed image can invalidate scores. Use `--force` with `run` to remeasure selected cells (previous states are archived). Only run one instance per machine: it uses the usual candidate server port and unloads configured Ollama models.

The most recent selection's aggregate report is `~/.local-coding-eval/v1/REPORT.md`. `report` reads matching caches without starting models. It still checks local image IDs, weights and executable. Reissue it without filters for the full matrix. Results, transcripts and source changes are private. Do not publish `runs/` or include it in any agent workspace.

## Grades

| Grade | First time all required checks pass |
|---|---|
| A | Initial handoff |
| B | After a user describes what still doesn't work |
| C | After a more concrete reproduction or expectation |
| D | After explicit technical guidance |
| F | Not solved after all four attempts |

**A+B+C** is the primary success rate; through D is the assisted ceiling. Denominators include only completed sessions. Always show the unscored count. Don't compare partial rows as if they were complete. This is a test of selected behavior, not a guarantee of merge quality. Time spent and patch size do not determine the grade.

After each handoff the runner sends only a source snapshot into a new grader container. Feedback is an ordered, deduplicated concatenation of the current failures' prewritten notes at that round's level. A resolved issue disappears. A regression returns at the current level. The model sees neither private tests nor raw grading output. A clarification request counts as a handoff. On success it stops immediately; it doesn't ask models to make unnecessary further edits. Tests can be blunt: some check groups share a note, and the simulated user cannot answer arbitrary questions.

## Reproduction and safeguards

- 32K server context, requested `low` effort, temperature 0.6, top-p 0.95, seed 42. The greedy calibration runs repeatedly exhausted output limits and are excluded. Each call allows 8,192 output tokens. Context compaction preserves user instructions and recent complete exchanges. Three truncated responses or 60 assistant calls end a round and grade the current tree. A timed-out shell command (180 s) is reported to the model. These are safeguards, not speed goals; inspect handoff reasons before interpreting failures. Rerunning the protocol does not guarantee bit-identical model responses.
- Clean Linux containers, unprivileged user, no Internet, no host mounts, no credentials or Docker socket, four CPUs, 4 GiB RAM and 256 processes per container. Only source changes are transferred; build products and scratch files do not survive restart or grading. Grade snapshots rather than letting an agent claim tests passed. A sandbox limits exposure but does not make an adversarial model a trusted grader.
- One session per model/ticket. The cache key covers model config, GGUF digest (cached by file identity), runtime binary, OS, server settings, runner code, sandbox code, ticket, feedback, grader and image ID. Force a fresh run if a relevant external factor changed without a fingerprint change. State is saved atomically after each graded round. On restart a fresh checkout receives the last source changes and the saved conversation. An interrupted round may be repeated. Infrastructure errors are not F grades; fix and rerun. Avoid changing the task, grading or feedback mid-comparison.
- Each pack has `tickets.json` (mapping IDs like `X1` to `prompt` and `feedback`, a map of check IDs to exactly three user messages), `build.py` (called with repository root and group letter), `common.py` and one `<letter>.py` grader. A grader reads `TICKET`, prints a JSON list of active check IDs and exits successfully, or raises on infrastructure failure. Reserve `protected` for changed protected files and `regression` for failed build/existing tests. `good/<ID>.json` and `partial/<ID>.json` are maps from relative source paths to replacement file contents or null for deletion. `calibrate` requires the original to fail new checks only, the good control to pass and the incomplete control to fail new checks. Recalibrate after modifying any fixture, test or build recipe.
