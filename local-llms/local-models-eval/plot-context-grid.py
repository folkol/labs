# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Plot context-grid CSV results as next-turn heatmaps or legacy diagnostics."""
import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt


def klabel(value):
    return f"{value / 1024:g}K"


def load(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return [r for r in csv.DictReader(handle) if r["status"] == "ok"]


def matrix(rows, field, contexts=None):
    xs = contexts or sorted({int(r["requested_context"]) for r in rows})
    ys = contexts or sorted({int(r["max_context"]) for r in rows})
    values = {(int(r["requested_context"]), int(r["max_context"])): float(r[field])
              for r in rows if r.get(field)}
    return xs, ys, [[values.get((x, y), math.nan) for x in xs] for y in ys]


def next_turn_plot(rows, output, contexts=None):
    model = rows[0]["model"]
    ollama = rows[0]["backend"] == "ollama"
    vram_field, vram_title = "vram_before_mb", "Reported VRAM before request (MiB)"
    if ollama:
        vram_field, vram_title = "vram_after_mb", "GPU VRAM after request (MiB)"
        if all(row.get("ollama_size_vram_bytes") for row in rows):
            vram_field, vram_title = "vram_mib", "Ollama model VRAM (MiB)"
            for row in rows:
                row[vram_field] = float(row["ollama_size_vram_bytes"]) / 2**20
    metrics = [("decode_tps", "Next-turn decode (tok/s)", "viridis"),
               ("elapsed_s", "End-to-end next-turn latency (s)", "magma_r"),
               (vram_field, vram_title, "cividis")]
    fig, axes = plt.subplots(1, 3, figsize=(20, 8))
    for ax, (field, title, cmap) in zip(axes, metrics):
        xs, ys, data = matrix(rows, field, contexts)
        image = ax.imshow(data, origin="lower", aspect="auto", cmap=cmap, interpolation="nearest")
        ax.set_title(title)
        ax.set_xlabel("Occupied context (synthetic history)")
        ax.set_xticks(range(len(xs)), [klabel(x) for x in xs], rotation=60, ha="right", fontsize=8)
        ax.set_yticks(range(len(ys)), [klabel(y) for y in ys], fontsize=8)
        fig.colorbar(image, ax=ax, shrink=.82)
    axes[0].set_ylabel("Configured maximum context")
    raw = [int(r["raw_prompt_tokens"]) for r in rows if r.get("raw_prompt_tokens")]
    api = [int(r["prompt_tokens"]) for r in rows if r.get("prompt_tokens")]
    fig.suptitle(f"{model}: next-turn context grid", fontsize=17, y=.975)
    history = f"Synthetic history: {min(raw):,}–{max(raw):,} tokens." if raw else "History occupancy is estimated."
    reported = f" API reported {min(api):,}–{max(api):,} prompt tokens." if api else ""
    fig.text(.5, .935, history + reported + " Blank cells have no measurement.",
             ha="center", va="top", fontsize=10)
    fig.subplots_adjust(left=.06, right=.985, bottom=.16, top=.84, wspace=.28)
    fig.savefig(output, dpi=180)
    print(output)


def allocated_plot(rows, output):
    grouped = defaultdict(list)
    for row in rows:
        grouped[int(row["max_context"])].append(row)
    contexts = sorted(grouped)
    decode = [statistics.median(float(r["decode_tps"]) for r in grouped[c]) for c in contexts]
    prompt = [statistics.median(float(r["prompt_tps"]) for r in grouped[c]) for c in contexts]
    vram = [statistics.median(float(r["vram_before_mb"]) for r in grouped[c]
                              if r["vram_before_mb"]) / 1024 for c in contexts]
    actual = [int(r["prompt_tokens"]) for r in rows if r["prompt_tokens"]]
    model = rows[0]["model"]

    fig, axes = plt.subplots(3, 1, figsize=(13, 11), sharex=True)
    colors = {"decode": "#2166ac", "prompt": "#ef8a62", "vram": "#b35806"}
    axes[0].plot(contexts, decode, "o-", color=colors["decode"], linewidth=2.2)
    axes[0].set_ylabel("Decode tok/s")
    axes[0].set_ylim(min(decode) * .9, max(decode) * 1.12)
    axes[0].grid(True, alpha=.25)
    start = decode[0]
    for x, y in zip(contexts, decode):
        axes[0].annotate(f"{y:.0f}  (−{(1-y/start)*100:.0f}%)", (x, y), xytext=(0, 8),
                         textcoords="offset points", ha="center", fontsize=8)
    axes[1].plot(contexts, prompt, "s-", color=colors["prompt"], linewidth=2.2)
    axes[1].set_ylabel("Prompt prefill tok/s")
    axes[1].set_ylim(min(prompt) * .9, max(prompt) * 1.08)
    axes[1].grid(True, alpha=.25)
    axes[2].plot(contexts, vram, "o-", color=colors["vram"], linewidth=2.2)
    axes[2].fill_between(contexts, vram, min(vram) - .3, color=colors["vram"], alpha=.15)
    axes[2].set_ylabel("Process VRAM (GiB)")
    axes[2].set_xlabel("Configured maximum context")
    axes[2].grid(True, alpha=.25)
    axes[2].set_xticks(contexts)
    axes[2].set_xticklabels([klabel(c) for c in contexts], rotation=45, ha="right")
    fig.suptitle(f"{model}: allocated-context performance", fontsize=16)
    fig.text(.5, .94, f"Actual prompt: {min(actual):,}–{max(actual):,} tokens. Legacy first run.",
             ha="center", color="#9c2f00")
    fig.tight_layout(rect=(0, 0, 1, .92), h_pad=2.2)
    fig.savefig(output, dpi=180)
    print(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--legacy-allocated", action="store_true")
    parser.add_argument("--full-sweep", action="store_true",
                        help="show the full 16K–256K axes, leaving unmeasured cells blank")
    args = parser.parse_args()
    rows = load(args.csv)
    if not rows:
        raise SystemExit("no successful rows")
    suffix = "-allocated-context.png" if args.legacy_allocated else "-next-turn-grid.png"
    output = args.output or args.csv.with_name(args.csv.stem + suffix)
    if args.legacy_allocated:
        allocated_plot(rows, output)
    else:
        contexts = list(range(16384, 262145, 16384)) if args.full_sweep else None
        next_turn_plot(rows, output, contexts)


if __name__ == "__main__":
    main()
