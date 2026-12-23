# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib"]
# ///
"""Generate cross-model context-grid summary charts."""
import argparse
import csv
import math
from pathlib import Path

import matplotlib.pyplot as plt


def load(paths):
    datasets = {}
    for path in paths:
        rows = [r for r in csv.DictReader(path.open(newline="", encoding="utf-8")) if r["status"] == "ok"]
        if rows:
            datasets[rows[0]["model"]] = rows
    return datasets


def k(value):
    return value / 1024


def closest_max(rows, occupied):
    choices = sorted({int(r["max_context"]) for r in rows if int(r["requested_context"]) >= occupied})
    return choices[-1] if choices else None


def plot_summary(datasets, output):
    fig, axes = plt.subplots(2, 2, figsize=(16, 11))
    colors = plt.get_cmap("tab10")

    # Occupied-context scaling: use each model's largest successful max-context row.
    ax = axes[0, 0]
    for index, (name, rows) in enumerate(datasets.items()):
        max_ctx = max(int(r["max_context"]) for r in rows)
        selected = sorted((int(r["requested_context"]), float(r["decode_tps"]))
                          for r in rows if int(r["max_context"]) == max_ctx)
        ax.plot([k(x) for x, _ in selected], [y for _, y in selected], "o-",
                label=f"{name} (max {k(max_ctx):g}K)", color=colors(index))
    ax.set_title("Decode speed vs occupied context")
    ax.set_xlabel("Occupied context (K tokens)")
    ax.set_ylabel("Decode tok/s")
    ax.grid(True, alpha=.25)
    ax.legend(fontsize=8)

    # Fixed 16K occupancy across max context: directly tests unused allocation overhead.
    ax = axes[0, 1]
    occupied = 16384
    for index, (name, rows) in enumerate(datasets.items()):
        selected = sorted((int(r["max_context"]), float(r["decode_tps"]))
                          for r in rows if int(r["requested_context"]) == occupied)
        ax.plot([k(x) for x, _ in selected], [y for _, y in selected], "o-",
                label=name, color=colors(index))
    ax.set_title("Unused max-context overhead (16K occupied)")
    ax.set_xlabel("Configured maximum context (K tokens)")
    ax.set_ylabel("Decode tok/s")
    ax.grid(True, alpha=.25)
    ax.legend(fontsize=8)

    # End-to-end latency at largest successful max context.
    ax = axes[1, 0]
    for index, (name, rows) in enumerate(datasets.items()):
        max_ctx = max(int(r["max_context"]) for r in rows)
        selected = sorted((int(r["requested_context"]), float(r["elapsed_s"]))
                          for r in rows if int(r["max_context"]) == max_ctx)
        ax.plot([k(x) for x, _ in selected], [y for _, y in selected], "o-",
                label=name, color=colors(index))
    ax.set_title("Next-turn latency vs occupied context")
    ax.set_xlabel("Occupied context (K tokens)")
    ax.set_ylabel("End-to-end latency (s)")
    ax.grid(True, alpha=.25)
    ax.legend(fontsize=8)

    # VRAM by configured maximum context, sampled before the first request in each row.
    ax = axes[1, 1]
    for index, (name, rows) in enumerate(datasets.items()):
        points = {}
        for row in rows:
            max_ctx = int(row["max_context"])
            if row["vram_before_mb"]:
                points.setdefault(max_ctx, float(row["vram_before_mb"]) / 1024)
        selected = sorted(points.items())
        ax.plot([k(x) for x, _ in selected], [y for _, y in selected], "o-",
                label=name, color=colors(index))
    ax.set_title("VRAM allocation vs maximum context")
    ax.set_xlabel("Configured maximum context (K tokens)")
    ax.set_ylabel("Process VRAM (GiB)")
    ax.grid(True, alpha=.25)
    ax.legend(fontsize=8)

    fig.suptitle("Next-turn context performance summary", fontsize=18, y=.98)
    fig.text(.5, .945,
             "Occupied context causes gradual slowdown; unused maximum allocation is mostly a VRAM cost.",
             ha="center", fontsize=11)
    fig.subplots_adjust(left=.075, right=.97, bottom=.075, top=.89, hspace=.3, wspace=.23)
    fig.savefig(output, dpi=180)
    print(output)


def plot_relative(datasets, output):
    fig, ax = plt.subplots(figsize=(11, 7))
    for name, rows in datasets.items():
        max_ctx = max(int(r["max_context"]) for r in rows)
        selected = sorted((int(r["requested_context"]), float(r["decode_tps"]))
                          for r in rows if int(r["max_context"]) == max_ctx)
        baseline = selected[0][1]
        ax.plot([k(x) for x, _ in selected], [100 * y / baseline for _, y in selected],
                "o-", label=name)
    ax.axhline(100, color="black", linewidth=.8, alpha=.4)
    ax.set_title("Relative decode performance at increasing occupied context")
    ax.set_xlabel("Occupied context (K tokens)")
    ax.set_ylabel("Percent of smallest-context decode speed")
    ax.grid(True, alpha=.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    print(output)


def plot_feasible(datasets, output):
    names = list(datasets)
    contexts = list(range(16384, 262145, 16384))
    fig, axes = plt.subplots(1, len(names), figsize=(17, 6), squeeze=False)
    for ax, name in zip(axes[0], names):
        rows = datasets[name]
        success = {(int(r["requested_context"]), int(r["max_context"])) for r in rows}
        data = []
        for maximum in contexts:
            line = []
            max_exists = any(int(r["max_context"]) == maximum for r in rows)
            for occupied in contexts:
                if occupied + 1024 > maximum:
                    line.append(math.nan)
                elif (occupied, maximum) in success:
                    line.append(1)
                elif not max_exists:
                    line.append(0)
                else:
                    line.append(0)
            data.append(line)
        cmap = plt.matplotlib.colors.ListedColormap(["#d73027", "#1a9850"])
        ax.imshow(data, origin="lower", aspect="auto", cmap=cmap, vmin=0, vmax=1)
        ax.set_title(name)
        ax.set_xlabel("Occupied context")
        ax.set_xticks(range(0, 16, 2), [f"{16*(i+1)}K" for i in range(0, 16, 2)], rotation=45)
        ax.set_yticks(range(0, 16, 2), [f"{16*(i+1)}K" for i in range(0, 16, 2)])
    axes[0][0].set_ylabel("Maximum context")
    fig.suptitle("Feasible context region (green = success, red = unavailable/OOM)", fontsize=16)
    fig.subplots_adjust(left=.06, right=.98, bottom=.15, top=.86, wspace=.2)
    fig.savefig(output, dpi=180)
    print(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="*", type=Path,
                        help="result CSVs; defaults to the newest CSV for each model in --input-dir")
    parser.add_argument("--input-dir", type=Path, default=Path("context-grid-results"))
    parser.add_argument("--output-dir", type=Path, default=Path("context-grid-results"))
    args = parser.parse_args()
    paths = args.csv
    if not paths:
        newest = {}
        for path in args.input_dir.glob("context-grid-*.csv"):
            try:
                rows = load([path])
            except (OSError, KeyError, ValueError):
                continue
            for model in rows:
                if model not in newest or path.stat().st_mtime > newest[model].stat().st_mtime:
                    newest[model] = path
        paths = list(newest.values())
    if not paths:
        raise SystemExit(f"no context-grid CSVs found under {args.input_dir}")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    datasets = load(paths)
    plot_summary(datasets, args.output_dir / "context-grid-summary.png")
    plot_relative(datasets, args.output_dir / "context-grid-relative-performance.png")
    plot_feasible(datasets, args.output_dir / "context-grid-feasible-region.png")


if __name__ == "__main__":
    main()
