# -*- coding: utf-8 -*-
# Copyright (c) 2026 Torec Luik, Amsterdam UMC. All rights reserved.
# Use is subject to the BSD 2-Clause License in the LICENSE file at the root
# of this repository.
"""Regenerate the shallow-storage timing figures with matplotlib (authoring only).

Run: python docs/_figures/shallow_methods.py [--data measurements.json]
     [--output figure.svg] [--steps-output steps.svg] [--png]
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
DEFAULT_STEPS_OUTPUT = HERE.parent / "_static" / "figures" / "shallow-steps-1.8.0.svg"
SCHEMA = "plate-phases-v1"
CONFIGURATIONS = (("full", "Full"), ("remote", "Remote shallow"))
# Per-run values are stored unrounded; allow only floating-point noise.
TOLERANCE = 1e-6
INK = "#172d40"
# Plotted stage groups: (legend name, colour, label ink, stage keys).
PHASE_GROUPS = [
    ("Submission and worker queue", "#5f6b78", "white",
     ("submission_worker_queue",)),
    # The full and remote runs record the same input transfer task under
    # different stage names; see README.txt.
    ("Input preparation and transfer", "#9bbbcf", INK,
     ("input_preparation_transfer", "input_conversion", "canonical_preparation")),
    ("Analysis execution", "#245b83", "white", ("analysis_execution",)),
    ("Remote shallower", "#b58a24", INK, ("remote_shallower_execution",)),
    ("Result handling", "#40957b", "white", ("result_handling",)),
    ("Registration, import queue and other", "#d8dee5", INK,
     ("registration_import_queue", "orchestration_unresolved")),
]
# The stage groups that shallow storage itself changes, for the second figure.
SHALLOW_STEP_NAMES = ("Remote shallower", "Result handling")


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
    for key in ("source_zarr_format", "result_zarr_format"):
        if run[key] not in (2, 3):
            raise ValueError(f"{name}: {key} must be 2 or 3")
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


def group_means(run: dict, groups: list[tuple]) -> list[float]:
    """Return the mean minutes of each plotted stage group.

    Args:
        run (dict): One configuration of one Plate.
        groups (list[tuple]): Stage groups to plot, as in PHASE_GROUPS.

    Returns:
        list[float]: Mean minutes per group, in the order of groups.
    """
    stages = run["stages_samples_min"]
    return [sum(mean(stages[key]) for key in keys) for *_, keys in groups]


def run_totals(run: dict, groups: list[tuple]) -> list[float]:
    """Return each run's minutes summed over the stages of the given groups.

    Args:
        run (dict): One configuration of one Plate.
        groups (list[tuple]): Stage groups to sum, as in PHASE_GROUPS.

    Returns:
        list[float]: One sum per run, in run order.
    """
    stages = run["stages_samples_min"]
    keys = [key for *_, group_keys in groups for key in group_keys]
    return [sum(stages[key][index] for key in keys)
            for index in range(len(run["total_samples_min"]))]


def plot_plate(ax: plt.Axes, plate: dict, groups: list[tuple]) -> None:
    """Draw one Plate's stacked stage means with the 95% CI of their sum.

    The interval and the dots use each run's sum over the plotted stages;
    with every stage plotted, that sum is the run's total elapsed time.

    Args:
        ax (plt.Axes): Panel to draw in.
        plate (dict): One Plate with its full and remote configurations.
        groups (list[tuple]): Stage groups to plot, as in PHASE_GROUPS.
    """
    runs = [plate["runs"][mode] for mode, _ in CONFIGURATIONS]
    samples_per_run = [run_totals(run, groups) for run in runs]
    summaries = [mean_with_ci(samples) for samples in samples_per_run]
    upper = max([summary["ci95_high"] for summary in summaries]
                + [v for samples in samples_per_run for v in samples])
    for x, (run, samples, summary) in enumerate(zip(runs, samples_per_run, summaries)):
        bottom = 0
        for minutes, (_, color, ink, _) in zip(group_means(run, groups), groups):
            if minutes <= 0:
                continue
            ax.bar(x, minutes, bottom=bottom, width=.56, color=color,
                   linewidth=0, zorder=3)
            if minutes >= upper * .045:
                # Stage labels sit left of centre, clear of the error bar.
                ax.text(x - .15, bottom + minutes / 2, f"{minutes:.1f}", ha="center",
                        va="center", fontsize=9, color=ink, zorder=4)
            bottom += minutes
        ax.errorbar(x, summary["mean"],
                    yerr=[[summary["mean"] - summary["ci95_low"]],
                          [summary["ci95_high"] - summary["mean"]]],
                    fmt="none", ecolor=INK, capsize=5, linewidth=1.3, zorder=5)
        # Deterministic jitter within the bar's right half, clear of the labels.
        offsets = [-.03 + .24 * j / max(len(samples) - 1, 1) for j in range(len(samples))]
        ax.scatter([x + offset for offset in offsets], samples, s=16,
                   facecolor="white", edgecolor=INK, linewidth=.9, zorder=5)
    labels = [f"{name}\nv{run['source_zarr_format']} source\nn = {run['n']}"
              for (_, name), run in zip(CONFIGURATIONS, runs)]
    ax.set_title(f"{plate['label']}: {plate['wells']} wells,\n{plate['images']:,} images",
                 fontsize=11.5, pad=10)
    ax.set_xticks([0, 1], labels, fontsize=10)
    ax.set(xlim=(-.55, 1.55), ylim=(0, upper * 1.08))
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", length=0, pad=6)
    ax.grid(axis="y", alpha=.15)
    ax.set_axisbelow(True)


def plot_stage_figure(data: dict, groups: list[tuple], title: str, subtitle: str,
                      output: Path, png: bool = False) -> None:
    """Write one timing figure: one panel per Plate, minutes on the Y axis.

    Args:
        data (dict): Validated measurements.
        groups (list[tuple]): Stage groups to plot, as in PHASE_GROUPS.
        title (str): Figure heading.
        subtitle (str): Line under the heading saying what the marks show.
        output (Path): SVG file to write.
        png (bool): Also write a PNG next to the SVG.
    """
    plates = data["plates"]
    fig, axes = plt.subplots(1, len(plates), figsize=(12, 6.6), squeeze=False)
    fig.text(.015, .985, title, fontsize=14, weight="bold", va="top")
    fig.text(.015, .935, subtitle, fontsize=10, color="#526171", va="top")
    for ax, plate in zip(axes[0], plates):
        plot_plate(ax, plate, groups)
    axes[0, 0].set_ylabel("Minutes", fontsize=11)
    fig.legend(handles=[Patch(facecolor=color, label=name)
                        for name, color, _, _ in groups],
               loc="lower center", bbox_to_anchor=(.5, 0), ncol=4,
               frameon=False, fontsize=10)
    fig.subplots_adjust(left=.07, right=.99, top=.80, bottom=.215, wspace=.28)
    fig.savefig(output, metadata={"Date": None, "Title": data["title"]})
    if png:
        fig.savefig(output.with_suffix(".png"), dpi=150)
    plt.close(fig)


def main() -> None:
    """Parse arguments, validate the data and write both figures."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="Figure of every stage")
    parser.add_argument("--steps-output", type=Path, default=DEFAULT_STEPS_OUTPUT,
                        help="Figure of the stages shallow storage changes")
    parser.add_argument("--png", action="store_true", help="Also write PNGs beside the SVGs")
    args = parser.parse_args()
    for output in (args.output, args.steps_output):
        if output.suffix.lower() != ".svg":
            parser.error("--output and --steps-output must be SVG filenames")
    try:
        data = load_measurements(args.data)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f"Invalid measurement data: {exc}")
    plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans", "sans-serif"],
                         "font.size": 11, "svg.fonttype": "none",
                         "svg.hashsalt": "biomero-shallow-results",
                         "savefig.facecolor": "white"})
    shallow_steps = [group for group in PHASE_GROUPS if group[0] in SHALLOW_STEP_NAMES]
    figures = [
        (PHASE_GROUPS, "Elapsed time from submission to registered result",
         "Bars: mean minutes per stage over n runs. Error bar: 95% CI of the mean "
         "total (Student t). Dots: individual run totals. Scale varies by Plate.",
         args.output),
        (shallow_steps, "Steps that shallow storage changes",
         "Bars: mean minutes per step over n runs. Error bar: 95% CI of the mean "
         "per-run sum of these steps (Student t). Dots: individual run sums. "
         "Scale varies by Plate.",
         args.steps_output),
    ]
    for groups, title, subtitle, output in figures:
        output.parent.mkdir(parents=True, exist_ok=True)
        plot_stage_figure(data, groups, title, subtitle, output, args.png)


if __name__ == "__main__":
    main()
