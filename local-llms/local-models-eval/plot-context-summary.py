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
        with path.open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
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

    # VRAM by maximum context, using the first successful cell at each maximum.
    ax = axes[1, 1]
    for index, (name, rows) in enumerate(datasets.items()):
        points = {}
        for row in rows:
            max_ctx = int(row["max_context"])
            if row.get("ollama_size_vram_bytes"):
                points.setdefault(max_ctx, float(row["ollama_size_vram_bytes"]) / 2**30)
            else:
                field = "vram_after_mb" if row.get("backend") == "ollama" else "vram_before_mb"
                if row.get(field):
                    points.setdefault(max_ctx, float(row[field]) / 1024)
        selected = sorted(points.items())
        ax.plot([k(x) for x, _ in selected], [y for _, y in selected], "o-",
                label=name, color=colors(index))
    ax.set_title("VRAM allocation vs maximum context")
    ax.set_xlabel("Configured maximum context (K tokens)")
    ax.set_ylabel("Reported VRAM (GiB)")
    ax.grid(True, alpha=.25)
    ax.legend(fontsize=8)

    fig.suptitle("Next-turn context performance summary", fontsize=18, y=.98)
    fig.text(.5, .945, "Successful grid cells only; see the feasibility chart for failed cells.",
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


def feasibility_matrix(rows, contexts):
    failed_maximums = set()
    cells = {}
    for row in rows:
        maximum = int(row["max_context"])
        if row["status"] == "startup_error":
            failed_maximums.add(maximum)
        elif row["requested_context"]:
            key = (maximum, int(row["requested_context"]))
            cells[key] = max(cells.get(key, 0), int(row["status"] == "ok"))
    return [[math.nan if occupied + 1024 > maximum else
             cells.get((maximum, occupied), 0 if maximum in failed_maximums else math.nan)
             for occupied in contexts] for maximum in contexts]


def plot_feasible(datasets, output):
    names = list(datasets)
    contexts = list(range(16384, 262145, 16384))
    cols = min(4, len(names))
    height = math.ceil(len(names) / cols)
    fig, axes = plt.subplots(height, cols, figsize=(4.2 * cols, 3.8 * height + 1), squeeze=False,
                             layout="constrained")
    cmap = plt.matplotlib.colors.ListedColormap(["#d73027", "#1a9850"])
    ticks = range(0, len(contexts), 2)
    labels = [f"{contexts[i] // 1024}K" for i in ticks]
    for i, (ax, name) in enumerate(zip(axes.flat, names)):
        ax.imshow(feasibility_matrix(datasets[name], contexts), origin="lower", aspect="auto",
                  cmap=cmap, vmin=0, vmax=1, interpolation="nearest")
        ax.set_title(name)
        ax.set_xlabel("Occupied context")
        if i % cols == 0:
            ax.set_ylabel("Maximum context")
        ax.set_xticks(ticks, labels, rotation=45)
        ax.set_yticks(ticks, labels)
    for ax in list(axes.flat)[len(names):]:
        ax.set_visible(False)
    fig.suptitle("Context grid: green = success, red = recorded error, blank = not measured", fontsize=14)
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
    if not datasets:
        raise SystemExit("no recorded grid cells")
    successful = {name: ok for name, rows in datasets.items() if (ok := [r for r in rows if r["status"] == "ok"])}
    if successful:
        plot_summary(successful, args.output_dir / "context-grid-summary.png")
        plot_relative(successful, args.output_dir / "context-grid-relative-performance.png")
    plot_feasible(datasets, args.output_dir / "context-grid-feasible-region.png")


if __name__ == "__main__":
    main()
