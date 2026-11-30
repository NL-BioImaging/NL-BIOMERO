Shallow-Zarr results figures
============================

Data:       data/shallow-plate-timings-1.8.0.json (1.8.0 phase timings)
            data/shallow-plate-comparison.json (earlier Plate-scale campaign)
            data/shallow-846-image.json (historical local/remote pair)
Processing: shallow_methods.py, shallow_campaign.py
Published:  ../_static/figures/shallow-timings-1.8.0.svg
            ../_static/figures/shallow-results.svg

With matplotlib and scipy installed, regenerate the figures from the repository root:

    python docs/_figures/shallow_methods.py --data docs/_figures/data/shallow-plate-timings-1.8.0.json --output docs/_static/figures/shallow-timings-1.8.0.svg
    python docs/_figures/shallow_methods.py

The script selects the plot from the data file's schema; the second command uses
the default data and output (the earlier campaign).

Use a new data file without changing the plotting code:

    python docs/_figures/shallow_methods.py --data new-run.json --output comparison.svg --png

1.8.0 phase timings
-------------------

The plate-phases-v1 schema follows plate-comparison-v1 where the data allow:
a plates list with full and remote configurations per Plate, and per run
zarr_format, n, total_min and stages_min. A phases map names and describes the
stage keys. Sizes were reported in MB rather than exact bytes, so stored_mb
(retained compressed Zarr, MB = 10^6 bytes) replaces stored_bytes. Stages are
exclusive: they must sum to total_min within the 0.1-minute report rounding,
and every run lists every stage (0 when a stage does not apply). The figure
draws one horizontal stacked bar per Plate and configuration, with a separate
time scale per Plate. Small stages are grouped for legibility: input
preparation/transfer with input conversion ("Input preparation"), and result
registration/import queue with unresolved orchestration time; the grouping and
colours are defined once in PHASE_GROUPS in shallow_campaign.py. Unlike the
earlier figure, canonical preparation is shown separately from input
preparation, and "Result handling" also includes label-store discovery, import
and cleanup, so it is broader than "Return / packaging / extraction". Segment
labels are grouped sums.

Optional fields are kept for the guide's text and are not plotted:
result_handling_detail_min (inclusive import-script wall times, which overlap
adjacent stages and do not sum to result_handling; 0 for label-store discovery
means about zero), result_files, canonical_source_read_gb, shallower_helper and
slurm. Null would mean unknown; the current file has no unknown values. Each
configuration ran once (n=1), so no variation is estimated; the earlier campaign
below indicates the run-to-run spread. Do not pool its elapsed times with these
runs: the shallow path and worker queueing changed in between.

Earlier Plate-scale campaign
----------------------------

The plate-comparison-v1 schema contains a plates list, with full and remote
configurations per Plate. stored_bytes counts retained compressed Zarr files,
excluding shared source and non-Zarr outputs. total_min and stages_min are the
reported mean wall-clock minutes; helper_execution_s retains separately reported
second precision. n records technical repetitions. total_sd_min and optional
stored_sd_bytes supply sample SDs for elapsed time and retained bytes. Panel A
uses one sample SD; panel B uses a Student-t 95% confidence interval for the mean:
t(0.975, n-1) * SD / sqrt(n), for n >= 2. Null means unknown, not zero.
Storage SDs are divided by the Full mean to use the same percent scale as the
bars; they do not estimate uncertainty of a ratio. Do not sum stage SDs to obtain
total SD (stages covary). For adjusted elapsed time, supply adjusted_total_sd_min
computed from adjusted per-run times; the original total SD is not reused.
total_samples_min supplies individual runtimes, plotted with deterministic
horizontal offsets. Its length and mean must match n and total_min (allowing
report rounding). Limits include every point; no outliers are removed.
Timing headings show an unpaired Welch 95% CI for Remote minus Full. Runs are
not assumed paired just because their replicate numbers match. Both difference
CIs include zero in this dataset; do not claim a demonstrated speedup.
These are approximate intervals assuming independent runs, not a hierarchical
benchmark model. Shared load, skew and first-use/warm cache history limit that
assumption. The points expose variation that a mean alone would hide. See
Kalibera and Jones, Rigorous Benchmarking in Reasonable Time:
https://kar.kent.ac.uk/33611/

Current SDs come from the supplied summary.json groups and were independently
recomputed from its per-run values. Small and medium configurations have n=10
and n=3, respectively; the large configurations have n=1 and retain null SDs.
Mean values retain the original report rounding; SDs use the supplied precision.

The source report's SHA-256 is recorded in provenance; the original is archived
outside the published documentation. Source metadata repair and recovery are
recorded as qualifications on the affected configurations, not hidden.

For the recovered large Full run, excluded_wait_stage identifies only the
explicit failed-state/awaiting-manual-recovery interval. The plot subtracts this
interval, retaining the other reported stages and gaps. The original total and
all stages remain unchanged in JSON. The adjusted bar is labelled and is not
used to calculate a large-Plate speedup. Its partial return stage is not a
successful complete result transfer. Stage sums tolerate reported 0.01-minute
rounding; inconsistent data are rejected. The large shallow measurement records
repaired source metadata. Timings are compared as configurations because Full
uses v3 and Remote uses v2, not as an isolated effect of shallowing.

Storage is relative to each Plate's Full result, with identical scales. Time
panels use minutes and separate scales to keep small-Plate costs visible.
Input preparation sums compatibility, canonical preparation and other input
preparation/transfer; other work/waiting is the remainder of the plotted total.
The script derives labels, storage savings, time differences and stage stacks.

Historical single-pair format
-----------------------------

Regenerate the earlier comparison explicitly:

    python docs/_figures/shallow_methods.py --data docs/_figures/data/shallow-846-image.json --output historical.svg

Copy that JSON structure for another single-pair measurement. Byte fields contain logical byte
counts; timing fields are wall-clock seconds. Runs are plotted in JSON order;
the usual keys are full, local and remote. Omit local when comparing Full with
Remote only. The full reference is required. Add zarr_format (2 or 3) to show
the format on the axis, and an optional label to name another configuration.
Record provenance and comparison limits in title/notes. The current
Full byte/copy baseline comes from the local run's pre-shallow output; it is not
a separate timed Full workflow.
Storage uses the full archive's uncompressed file bytes, including the measurement
database, against all retained result files. Do not substitute the smaller Zarr-only
baseline while retaining measurement/database bytes in the shallow totals.

Use null for an unmeasured value, not zero. Full stored_bytes and
return_copy_validation_s must provide positive measured reference values.
An unmeasured complete run has timing: null. For a measured run, provide analysis_s,
total_s and a shallowing_stages_s map; use an empty map for a measured Full run.
Stage timings must not overlap and their sum must not exceed total_s. Other work
is calculated as the remainder, including transfer, staging and waiting.

The script calculates totals, percentages, headline savings, labels and axis limits
from the data. Once Full timing is supplied, it is plotted and becomes the time
reference; otherwise the first measured mode is used. Missing measurements remain
marked as unmeasured. Negative, non-finite or inconsistent timings are rejected.
Use one comparison file per plate/dataset. If Zarr formats differ, the chart uses
configuration-comparison headings: the difference cannot be attributed solely
to shallowing. Two runs are sufficient; a local-shallow run is optional.

The SVG is committed, so Sphinx does not need matplotlib. When replacing the
published dataset, update the guide's accompanying caption/table/text as well;
those describe the selected comparison and are not generated.
