# Local model eval

Speed, quality, and context limits for 11 local models against a Qwen3.8-27B baseline on an RTX 5090 (32 GB). Latest runs: **Windows, Dec 23–25, 2026** · **Linux, Dec 23, 2026**.

## Executive summary

- **Ornith is my everyday pick.** It decoded at about **326 tok/s** on Windows, scored 100 on thinking-off HumanEval and 95 on MBPP, and stayed responsive deep into the context grid. **MiniCPM5** led the separate short-turn speed probe at **376–385 tok/s**.
- **A context allocation can succeed and still be unusably slow.** At the same 64K occupied context, Nanbeige went from **8.1 seconds to 18 minutes** when its configured maximum rose from 144K to 160K. Windows later reported 9.4 GiB of shared GPU memory for llama-server, consistent with the slowdown coming from a spill into system RAM. Nanbeige’s sweep was stopped after 76 cells; the remaining 44 are blank, not failures.
- **Ollama softened Qwen’s Windows cliff, but didn’t eliminate the decode penalty.** At 32K requested occupancy, increasing the maximum from 128K to 256K took Qwen from **5.5 to 355 s** on llama-server, versus **8.5 to 11.2 s** on Ollama. Ollama’s decode rate still fell from **68.7 to 6.1 tok/s**. Ornith’s direct llama-server latency barely moved in the same comparison (**1.5 to 1.6 s**).
- **Thinking off was the better default for these short evals at a fixed budget.** Across nine models tested in both modes, average HumanEval was **97% off, 88% low, and 86% high**. Only **5 of 720** thinking-off answers hit the 2,048-token cap, versus **98** at low and **110** at high. That’s not a verdict against reasoning: retest with more output headroom before generalizing.

**Next run:** record the first clearly impractical cell, then leave the rest of that row unmeasured. Use the saved time for real long-context quality tasks and a reasoning-budget sweep.

### Muse Glimmer on Windows

| Thinking effort | Short edit | IFEval | GSM8K | HumanEval | MBPP |
|---|---:|---:|---:|---:|---:|
| `low` | 0.9 s | 95 | 95 | 100 | 95 |
| `high` | 2.0 s | 60 | 90 | 95 | 95 |

I’d use `low` for this workload: the edit was faster and none of the external scores improved at `high`. Glimmer has no native thinking-off mode, so use `low` as its baseline in no-thinking comparisons and label it `low`, not `off`. The published context grid requested `none`; it did not explicitly set or verify `low` for Glimmer. **That separate llama-server grid did measure decode:** at 256K maximum, Glimmer went from **83.9 tok/s and 6.0 s** at 32K occupied to **69.5 tok/s and 10.7 s** at 240K occupied. See the [Glimmer heatmap](context-grid-results/windows/llama/muse-glimmer-1.5-30b-next-turn-grid.png).

## Context results at a glance

![Windows llama-server context performance summary](context-grid-results/windows/llama/context-grid-summary.png)

![Nanbeige partial context heatmap, with unmeasured cells blank](context-grid-results/windows/llama/nanbeige4.3-3b-next-turn-grid.png)

[Windows and Linux context analysis, Ollama charts, per-model heatmaps, and CSVs →](CONTEXT-GRID.md)

## Method in brief

- **Local evals:** 16K context, one model at a time; a thinking-off speed probe, short edit timings, six deterministic tasks, and three qwen3.8-judged rubric tasks. The `low` and `high` profiles apply to thinking-on runs.
- **External evals:** 20 samples each for IFEval, GSM8K, HumanEval, and MBPP in the latest Windows suite. Thinking-off scores are shared across profiles; thinking-on scores are separate. One sample is five points. HumanEval and MBPP run in Docker.
- **Context grid:** Sweep configured maximum and synthetic occupied context independently from 16K to 256K. Measure next-turn latency and decode speed, **not** long-context answer quality. Caching, model loading, and prompt accounting differ across backends; the Windows and Linux runs also used different llama.cpp builds, so this is not an isolated OS comparison.

## Reports and reproduction

| | Full reports | Setup |
|---|---|---|
| Windows | [Low](REPORT-low.md) · [High](REPORT-high.md) | [Windows setup](EVAL-GUIDE.md#windows) |
| Linux | [Low](REPORT-linux-low.md) · [High](REPORT-linux-high.md) | [Linux setup](README.linux.md) |

See the [eval guide](EVAL-GUIDE.md) for hardware, task definitions, scoring marks, and standalone commands, and [model candidates](MODEL-CANDIDATES.md) for weights and quantizations.

```bash
uv run e2e.py        # native Windows, with Ollama and Docker running
uv run e2e-linux.py  # Linux, with Docker running
```

Add a candidate to `config.yaml` and rerun. Unchanged measurements are reused; reports and plots are rebuilt. Use `--force` to remeasure.
