# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Regenerate the shallow-storage timing figure with matplotlib (authoring only).

Run: python docs/_figures/shallow_methods.py [--data measurements.json]
     [--output figure.svg] [--png]
Measurements live in data/; see README.txt for their format.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import mean, stdev

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from scipy.stats import t as student_t

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE / "data" / "shallow-plate-timings-1.8.0.json"
DEFAULT_OUTPUT = HERE.parent / "_static" / "figures" / "shallow-timings-1.8.0.svg"
SCHEMA = "plate-phases-v1"
CONFIGURATIONS = (("full", "Full"), ("remote", "Remote shallow"))
# Per-run values are stored unrounded; allow only floating-point noise.
TOLERANCE = 1e-6
INK = "#172d40"
# Plotted stage groups: (legend name, colour, label ink, stage keys).
PHASE_GROUPS = [
    ("Submission and worker queue", "#5f6b78", "white",
     ("submission_worker_queue",)),
    ("Input preparation", "#9bbbcf", INK,
     ("input_preparation_transfer", "input_conversion")),
    ("Canonical preparation", "#a98fd0", INK, ("canonical_preparation",)),
    ("Analysis execution", "#245b83", "white", ("analysis_execution",)),
    ("Remote shallower", "#b58a24", INK, ("remote_shallower_execution",)),
    ("Result handling", "#40957b", "white", ("result_handling",)),
    ("Registration, import queue and other", "#d8dee5", INK,
     ("registration_import_queue", "orchestration_unresolved")),
]


def mean_with_ci(values: list[float]) -> dict:
    """Summarise runs as mean, sample SD and Student-t 95% CI.

    Args:
        values (list[float]): Per-run measurements, at least two.

    Returns:
        dict: n, mean, sd, ci95_low and ci95_high.
    """
    n = len(values)
    average = mean(values)
    sd = stdev(values)
    half_width = float(student_t.ppf(.975, n - 1)) * sd / math.sqrt(n)
    return {"n": n, "mean": average, "sd": sd,
            "ci95_low": average - half_width, "ci95_high": average + half_width}


def check_number(value: object, name: str) -> None:
    """Reject values that are not finite, non-negative numbers.

    Args:
        value (object): Value read from the data file.
        name (str): Field name for the error message.

    Raises:
        ValueError: If the value is not a finite, non-negative number.
    """
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0):
        raise ValueError(f"{name} must be a finite, non-negative number")


def validate_run(run: dict, stage_keys: set[str], name: str) -> None:
    """Check one configuration's per-run values against its stored summary.

    Args:
        run (dict): One configuration of one Plate.
        stage_keys (set[str]): Stage keys every run must report.
        name (str): Plate and configuration, for error messages.

    Raises:
        ValueError: If samples, stages or summary statistics disagree.
    """
    totals = run["total_samples_min"]
    if run["n"] < 2 or len(totals) != run["n"]:
        raise ValueError(f"{name}: n must match the number of runs (at least two)")
    if run["zarr_format"] not in (2, 3):
        raise ValueError(f"{name}: Zarr format must be 2 or 3")
    check_number(run["stored_gb"], f"{name}.stored_gb")
    stages = run["stages_samples_min"]
    if set(stages) != stage_keys:
        raise ValueError(f"{name}: stages must match the stage list")
    for index, total in enumerate(totals):
        check_number(total, f"{name}.total_samples_min")
        run_stages = [stages[key][index] for key in stage_keys]
        for minutes in run_stages:
            check_number(minutes, f"{name}.stages_samples_min")
        # Stages are exclusive, so each run's stages add up to its total.
        if abs(sum(run_stages) - total) > TOLERANCE:
            raise ValueError(f"{name}: run {index + 1} stages do not sum to its total")
    recomputed = mean_with_ci(totals)
    for key, value in recomputed.items():
        if abs(run["total_min"][key] - value) > TOLERANCE:
            raise ValueError(f"{name}: stored total_min.{key} does not match the runs")


def load_measurements(path: Path) -> dict:
    """Read and validate a plate-phases-v1 data file.

    Args:
        path (Path): JSON data file.

    Returns:
        dict: The validated measurements.

    Raises:
        ValueError: If the file does not follow the format in README.txt.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"schema must be {SCHEMA}")
    stage_keys = set(data["stages"])
    grouped = [key for *_, keys in PHASE_GROUPS for key in keys]
    if sorted(grouped) != sorted(stage_keys):
        raise ValueError("every stage must belong to exactly one plotted group")
    if not data["plates"]:
        raise ValueError("plates must not be empty")
    for plate in data["plates"]:
        for mode, _ in CONFIGURATIONS:
            validate_run(plate["runs"][mode], stage_keys, f"{plate['label']}.{mode}")
    return data


def group_means(run: dict) -> list[float]:
    """Return the mean minutes of each plotted stage group.

    Args:
        run (dict): One configuration of one Plate.

    Returns:
        list[float]: Mean minutes per group, in PHASE_GROUPS order.
    """
    stages = run["stages_samples_min"]
    return [sum(mean(stages[key]) for key in keys) for *_, keys in PHASE_GROUPS]


def plot_plate(ax: plt.Axes, plate: dict) -> None:
    """Draw one Plate's stacked stage means with the 95% CI of the total.

    Args:
        ax (plt.Axes): Panel to draw in.
        plate (dict): One Plate with its full and remote configurations.
    """
    runs = [plate["runs"][mode] for mode, _ in CONFIGURATIONS]
    upper = max([r["total_min"]["ci95_high"] for r in runs]
                + [v for r in runs for v in r["total_samples_min"]])
    for x, run in enumerate(runs):
        bottom = 0
        for minutes, (_, color, ink, _) in zip(group_means(run), PHASE_GROUPS):
            if minutes <= 0:
                continue
            ax.bar(x, minutes, bottom=bottom, width=.56, color=color,
                   edgecolor="white", linewidth=1.2, zorder=3)
            if minutes >= upper * .045:
                # Stage labels sit left of centre, clear of the error bar.
                ax.text(x - .15, bottom + minutes / 2, f"{minutes:.1f}", ha="center",
                        va="center", fontsize=9, color=ink, zorder=4)
            bottom += minutes
        total = run["total_min"]
        ax.errorbar(x, total["mean"],
                    yerr=[[total["mean"] - total["ci95_low"]],
                          [total["ci95_high"] - total["mean"]]],
                    fmt="none", ecolor=INK, capsize=5, linewidth=1.3, zorder=5)
        samples = run["total_samples_min"]
        # Deterministic jitter within the bar's right half, clear of the labels.
        offsets = [-.03 + .24 * j / max(len(samples) - 1, 1) for j in range(len(samples))]
        ax.scatter([x + offset for offset in offsets], samples, s=16,
                   facecolor="white", edgecolor=INK, linewidth=.9, zorder=5)
        ax.text(x, max(total["ci95_high"], max(samples)) + upper * .03,
                f"{total['mean']:.1f} min", ha="center", va="bottom",
                fontsize=10.5, weight="bold")
    labels = [f"{name}\nZarr v{run['zarr_format']}\nn = {run['n']}"
              for (_, name), run in zip(CONFIGURATIONS, runs)]
    ax.set_title(f"{plate['label']}: {plate['wells']} wells,\n{plate['images']:,} images",
                 fontsize=11.5, pad=10)
    ax.set_xticks([0, 1], labels, fontsize=10)
    ax.set(xlim=(-.55, 1.55), ylim=(0, upper * 1.15))
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", length=0, pad=6)
    ax.grid(axis="y", alpha=.15)
    ax.set_axisbelow(True)


def plot_phase_timings(data: dict, output: Path, png: bool = False) -> None:
    """Write the timing figure: one panel per Plate, minutes on the Y axis.

    Args:
        data (dict): Validated measurements.
        output (Path): SVG file to write.
        png (bool): Also write a PNG next to the SVG.
    """
    plates = data["plates"]
    fig, axes = plt.subplots(1, len(plates), figsize=(12, 6.6), squeeze=False)
    fig.text(.015, .985, "Elapsed time from submission to registered result",
             fontsize=14, weight="bold", va="top")
    fig.text(.015, .935, "Bars: mean minutes per stage. Error bars: 95% CI of the "
             "total (Student t). Dots: individual runs. Scale varies by Plate.",
             fontsize=10, color="#526171", va="top")
    for ax, plate in zip(axes[0], plates):
        plot_plate(ax, plate)
    axes[0, 0].set_ylabel("Minutes", fontsize=11)
    fig.legend(handles=[Patch(facecolor=color, edgecolor="white", label=name)
                        for name, color, _, _ in PHASE_GROUPS],
               loc="lower center", bbox_to_anchor=(.5, 0), ncol=4,
               frameon=False, fontsize=10)
    fig.subplots_adjust(left=.07, right=.99, top=.80, bottom=.215, wspace=.28)
    fig.savefig(output, metadata={"Date": None, "Title": data["title"]})
    if png:
        fig.savefig(output.with_suffix(".png"), dpi=150)
    plt.close(fig)


def main() -> None:
    """Parse arguments, validate the data and write the figure."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--png", action="store_true", help="Also write a PNG beside the SVG")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".svg":
        parser.error("--output must be an SVG filename")
    try:
        data = load_measurements(args.data)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Invalid measurement data: {exc}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans", "sans-serif"],
                         "font.size": 11, "svg.fonttype": "none",
                         "svg.hashsalt": "biomero-shallow-results",
                         "savefig.facecolor": "white"})
    plot_phase_timings(data, args.output, args.png)


if __name__ == "__main__":
    main()
