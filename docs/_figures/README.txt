Shallow-Zarr timing figures
===========================

Data:       data/shallow-plate-timings-1.8.0.json
Processing: shallow_methods.py
Published:  ../_static/figures/shallow-timings-1.8.0.svg (every stage)
            ../_static/figures/shallow-steps-1.8.0.svg (steps shallow storage changes)

With matplotlib and scipy installed, regenerate both figures from the repository root:

    python docs/_figures/shallow_methods.py

Use a new data file without changing the plotting code:

    python docs/_figures/shallow_methods.py --data new-runs.json --output timings.svg --steps-output steps.svg --png

The SVG is committed, so Sphinx does not need matplotlib. When replacing the
published dataset, update the guide's accompanying table and text as well;
they describe the selected runs and are not generated.

Data format (plate-phases-v1)
-----------------------------

provenance records the release, environment, period, workflow, component
versions and Plate format; notes record the comparison limits. stages names and
describes the stage keys. plates lists each Plate with its label, wells and
images, and a full and a remote configuration in runs.

Each configuration records source_zarr_format (the source store's format),
result_zarr_format (the result's format; the workflow writes Zarr v2), n,
stored_gb (retained compressed Zarr, GB = 10^9 bytes, identical across runs), result_files, total_samples_min (one
elapsed time per run, from submission until the result is registered) and
stages_samples_min (per stage, one value per run in the same order). Optional
per-run Slurm allocations are analysis_cpu_hours_allocated,
analysis_gpu_slice_hours and shallower_cpu_hours_allocated, and
result_handling_samples_min holds two steps inside result handling per run
(return_transfer_validation and label_store_discovery). These are used by the
guide's text and not plotted.

All per-run values are stored unrounded and statistics are computed from them;
round only for display. total_min holds n, the mean, the sample SD and the
Student-t 95% confidence interval of the mean on n-1 degrees of freedom
(ci95_low, ci95_high). The script recomputes these from total_samples_min and
rejects the file if they differ. Stages are exclusive: each run's stages must
sum to its total. n must be at least two; a single run has no interval.

Only runs made one at a time are included: n = 9, 3 and 3 per configuration
for the Small, Medium and Large Plates. A first run per configuration, made
alongside the other configurations while the shared storage was busy, is
excluded.

Figures
-------

Each figure has one panel per Plate, each with its own minute scale: X is the
configuration (with source format and n), Y is elapsed minutes. Bars stack
the mean minutes per stage over n runs, flush without gaps; the error bar
centred on each bar is the 95% CI of the mean total, and the dots overlaid on
the bar are the individual run totals (with a small deterministic horizontal
jitter in the right half of the bar, clear of the stage labels). The mean
totals and their CIs are not printed in the SVG; the guide's figure caption
gives them.

Stages are grouped for legibility. input_preparation_transfer (full runs) and
canonical_preparation (remote runs) are the same input transfer task,
including upload and unzip on Slurm, which the measurement harness named
differently: a v3 source is first exported from OMERO to a new v2 store, while
a v2 source is zipped directly from the existing store (shallow storage adds
canonical indexing). Both are shown, with input conversion, as "Input
preparation and transfer". Result registration/import queue and unresolved
orchestration time are shown together. The grouping and colours are defined
once in PHASE_GROUPS in shallow_methods.py. "Result handling" covers the ZIP
on the cluster, return transfer, copy and extraction, label-store discovery
and cleanup.

The second figure, "Steps that shallow storage changes", plots only the Remote
shallower and Result handling groups: the full bar is result handling only,
the remote-shallow bar stacks the remote shallower job and result handling.
Its error bar and dots use each run's sum of these two steps, computed from
stages_samples_min (not from the total elapsed time), with the same Student-t
95% CI. The guide's caption gives these means with their CIs and the two-sided
Welch t-test p-values of full versus remote shallow.
