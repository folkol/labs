# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml"]
# ///
"""Generate REPORT.md from results.json."""
import argparse
import json
from datetime import datetime
from pathlib import Path

from report_tables import EXTERNAL, agent_table, comparison, comparison_turn, low_profiles, memory_notes, unsupported, update_readme

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results.json"
TASK_ORDER = ["json_extract", "constraints", "math_word", "coding", "reasoning",
              "fix_it", "summarize", "rewrite_tone", "triage",
              *EXTERNAL]
JUDGED = {"summarize", "rewrite_tone", "triage"}
SAMPLED = set(EXTERNAL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(RESULTS))
    ap.add_argument("--out", default=str(HERE / "REPORT.md"))
    ap.add_argument("--note", default=None)
    ap.add_argument('--date', default=f'{datetime.now():%Y-%m-%d}')
    ap.add_argument('--update-readme', action='store_true', help='Refresh Windows tables from both profiles')
    args = ap.parse_args()
    results_path = Path(args.results)
    loaded = json.loads(results_path.read_text(encoding="utf-8"))
    rows = [r for r in loaded if r["name"] != "qwen3.8-27b"]  # candidates only
    baseline = next(r for r in loaded if r["name"] == "qwen3.8-27b")
    low = low_profiles(results_path, loaded)
    note = args.note or results_path.stem

    lines = [
        "# Local model eval — candidates vs qwen3.8-27b baseline",
        "",
        f"*{args.date} — {note}*",
        "",
        "[Latest comparisons](README.md#windows-results) · [Hardware, scoring, and tasks](EVAL-GUIDE.md)",
        "",
        "## Speed",
        "",
    ]
    turns = "turn_medium" in baseline["speed"]
    dual = "no_thinking_low" in baseline["speed"]

    def vs_rate(sp):
        a, b = sp["tok_per_s_mean"], baseline["speed"]["tok_per_s_mean"]
        if not a or not b:
            return "—"
        if sp is baseline["speed"]:
            return "1.00× (baseline)"
        ratio = a / b
        return f"{ratio:.2f}× faster" if ratio >= 1 else f"{1/ratio:.2f}× slower"

    def vs_turn(sp, key, block):
        a = (block or {}).get("seconds_mean")
        b = (baseline["speed"][key] or {}).get("seconds_mean")
        if a is None or b is None or a == 0:
            return "—"
        if sp is baseline["speed"]:
            return "1.00× (baseline)"
        ratio = b / a
        return f"{ratio:.2f}× faster" if ratio >= 1 else f"{1/ratio:.2f}× slower"

    def turn_cell(block):
        if not block or block["seconds_mean"] is None:
            return "—"
        mark = "" if block["finished"] == block["runs"] else "*"
        return f"{block['seconds_mean']}{mark}"

    def vs_base(sp, key):
        if sp is baseline["speed"]:
            return "1.00× (baseline)"
        ratio = sp[key]["tok_per_s_mean"] / baseline["speed"][key]["tok_per_s_mean"]
        return f"{ratio:.2f}× faster" if ratio >= 1 else f"{1/ratio:.2f}× slower"

    if turns:
        lines += [
            "Mode applies to TTFT, decode (512-token cap) and the comparison edit. "
            "Where thinking off is unsupported, `low` marks a low-effort measurement, including reasoning. "
            "Turn time is seconds until the model finishes a short edit, from send until it stops. "
            "A star means at least one run hit the token cap and was left out of the mean. "
            "A dash means no result (including unsupported thinking-off runs).",
            "",
            "| model | mode | TTFT (ms) | tok/s | vs baseline | comparison edit (s) | vs baseline | turn think (s) | vs baseline | effort |",
            "|---|---|---|---|---|---|---|---|---|---|",
        ]
        for r in [baseline] + rows:
            sp = r["speed"]
            ttft = sp["ttft_ms_mean"] if sp["ttft_ms_mean"] is not None else "—"
            rate = sp["tok_per_s_mean"] if sp["tok_per_s_mean"] is not None else "—"
            mode = 'low' if sp.get('decode_effort') == 'low' else 'off'
            turn = comparison_turn(r, low)
            lines.append(
                f"| {r['name']} | {mode} | {ttft} | {rate} | {vs_rate(sp)} "
                f"| {turn_cell(turn)} | {vs_turn(sp, 'turn_no_thinking_low', turn)} "
                f"| {turn_cell(sp['turn_medium'])} | {vs_turn(sp, 'turn_medium', sp['turn_medium'])} "
                f"| {sp.get('reasoning_effort', 'medium')} |"
            )
    elif dual:
        lines += [
            "tok/s counts every generated token, including the reasoning trace. "
            "Quality tasks run at medium effort with thinking on.",
            "",
            "| model | TTFT no-think (ms) | tok/s no-think | vs baseline | TTFT medium (ms) | tok/s medium | vs baseline |",
            "|---|---|---|---|---|---|---|",
        ]
        for r in [baseline] + rows:
            sp = r["speed"]
            low, med = sp["no_thinking_low"], sp["medium"]
            lines.append(
                f"| {r['name']} | {low['ttft_ms_mean']} | {low['tok_per_s_mean']} | {vs_base(sp, 'no_thinking_low')} "
                f"| {med['ttft_ms_mean']} | {med['tok_per_s_mean']} | {vs_base(sp, 'medium')} |"
            )
    else:
        lines += [
            "| model | TTFT (ms) | tok/s | speedup vs baseline |",
            "|---|---|---|---|",
        ]
        for r in [baseline] + rows:
            sp = r["speed"]
            if r is baseline:
                spstr = "1.00× (baseline)"
            else:
                ratio = sp["tok_per_s_mean"] / baseline["speed"]["tok_per_s_mean"]
                spstr = f"{ratio:.2f}× faster" if ratio >= 1 else f"{1/ratio:.2f}× slower"
            lines.append(f"| {r['name']} | {sp['ttft_ms_mean']} | {sp['tok_per_s_mean']} | {spstr} |")

    sample_n = next(
        (r["tasks"][tid]["details"].get("samples")
         for r in [baseline] + rows for tid in SAMPLED
         if tid in r["tasks"] and isinstance(r["tasks"][tid].get("details"), dict)
         and r["tasks"][tid]["details"].get("samples")),
        None,
    )
    lines += ["", "## Quality (0–100, judged = LLM rubric)", ""]
    if sample_n:
        lines += [
            f"External scores are percent correct on {sample_n} samples. † means thinking off. "
            "A star marks a judged score; ! flags possible paging in the trial monitor.",
            "",
        ]
    if any((comparison(r, tid, low)[0].get('details') or {}).get('reasoning_effort')
           for r in loaded for tid in SAMPLED):
        lines += ['‡ marks thinking on at the indicated effort. For models without an off mode, '
                  'both comparison matrices use the measured `low` score. See below for the profile-specific scores.', '']
    elif any(unsupported(r['tasks'].get(t, {})) for r in loaded for t in SAMPLED):
        lines += ['Glimmer and Mistral Nano lack an off mode. This Linux run did not measure their '
                  'thinking-on external scores; see the [separate Windows measurements](README.md#external-benchmarks).', '']
    header = "| task | " + " | ".join(r["name"] for r in [baseline] + rows) + " |"
    lines += [header, "|---" * (len(rows) + 2) + "|"]
    for tid in TASK_ORDER:
        cells = []
        present = False
        for r in [baseline] + rows:
            td, monitor = comparison(r, tid, low)
            v = td.get("score")
            if v is None and tid not in r["tasks"]:
                cells.append("—")
                continue
            present = True
            mark = "*" if tid in JUDGED else ("†" if tid in SAMPLED else "")
            if tid in SAMPLED:
                effort = (td.get("details") or {}).get("reasoning_effort")
                if effort and effort != 'none':
                    mark = f"‡ ({effort})"
            if monitor.get('spill'):
                mark += "!"
            cells.append(f"{v}{mark}" if v is not None else "—")
        if present or tid not in SAMPLED:
            lines.append(f"| {tid} | " + " | ".join(cells) + " |")

    thinking_rows = [r for r in [baseline] + rows if r.get("external_thinking")]
    if thinking_rows:
        external_tasks = [tid for tid in TASK_ORDER if any(tid in r["external_thinking"] for r in thinking_rows)]
        names = {"ifeval": "IFEval (strict)", "gsm8k": "GSM8K", "humaneval": "HumanEval", "mbpp": "MBPP"}
        lines += ["", "## External benchmarks with thinking on", "",
                  f"Percent correct on {sample_n} samples per benchmark at this profile’s requested effort.",
                  "", "| Model | Requested effort | " + " | ".join(names[tid] for tid in external_tasks) + " |",
                  "|---" * (len(external_tasks) + 2) + "|"]
        for r in thinking_rows:
            scores = r["external_thinking"]
            effort = next((s["details"]["reasoning_effort"] for s in scores.values()
                           if s.get("details", {}).get("reasoning_effort")), "—")
            cells = [str(scores[tid]["score"]) if scores.get(tid, {}).get("score") is not None else "—"
                     for tid in external_tasks]
            lines.append(f"| {r['name']} | {effort} | " + " | ".join(cells) + " |")

    lines += agent_table(loaded)
    if results_path.name in ('results-low.json', 'results-high.json'):
        lines += ["", "## Assisted coding (separate Windows run)", "",
                  "[December 25–26, 2026: all 220 sessions](REPORT-assisted.md). Glimmer and Mistral Nano "
                  "each finished 20/20 tasks with at most two ordinary corrections, Inkling 19/20 and Qwen3.8 "
                  "18/20. This used a separate low-effort shell/edit agent, not a comparison of profiles."]
    lines += memory_notes(loaded)
    if args.update_readme:
        if results_path.name != 'results-high.json':
            ap.error('--update-readme requires the Windows results-high.json')
        update_readme(results_path.with_name('README.md'), low, loaded)
    out = Path(args.out)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
