# Working with shallow OME-Zarr results

```{raw} html
<style>
.wy-nav-content { max-width: 1100px; }
.wy-table-responsive table { width: 100%; table-layout: fixed; }
.wy-table-responsive table td, .wy-table-responsive table th { white-space: normal; }
.wy-table-responsive code { overflow-wrap: anywhere; }
</style>
```

BIOMERO stores a workflow result as **retained data plus references to its known
managed input**. The result remains a distinct OMERO Image or Plate with its
own provenance. In our measurements this kept **84–90% less result data** at no
significant extra run time. Within OMERO and BIOMERO a shallow result works as
usual, and it can always be
{ref}`reconstructed <shallow-reconstruct-standalone>` into a complete,
standalone OME-Zarr. Only the stored result folder itself is not a valid
OME-Zarr image, so tools that open it directly need the reconstructed copy.

(shallow-why)=
## Why BIOMERO shallows results

BIOMERO gives a workflow one input folder and collects results only from one
output folder. With OME-Zarr the output therefore usually repeats the input
pixels next to what the workflow produced, such as a new `labels/` group, so
that it is valid on its own. BIOMERO prepared that input, so it knows where the
repeated pixels came from and can avoid storing them twice.

- **Only BIOMERO's own copies are shallowed:** managed data written by the
  importer and analyzer, never original acquisition data.
- **A shallow result stays usable in BIOMERO.** OMERO reads the source pixels,
  the viewer shows the labels, and a new workflow receives a reconstructed full
  input.
- **It is deliberately not a valid OME-Zarr until reconstructed.** The
  duplicate image arrays and their `multiscales` metadata are removed, so a
  generic reader fails instead of silently showing blank images.
- **The format is interim.** It is BIOMERO-private and is expected to change
  when OME-NGFF RFC-8 (collections) is available.

## On disk: shallow off versus on

**Example: one 2D v2 Image, unchanged intensities, one new `cells` label.**
Grey borders show shallow off, purple shallow on; blue fills are pixels, green
labels, yellow reference metadata.

```{raw} html
:file: ../_includes/shallow-file-trees.html
```

The blue image chunks disappear from the result; the source keeps those pixels.
The workflow's green labels remain. A shallow result gains `.biomero*` manifest
and record files, described in the [BIOMERO file reference](biomero-files.md).
A Plate repeats this layout per field; Zarr v3 works the same way.

## In OMERO: two different references

```{mermaid} ../_diagrams/shallow-references.mmd
```

With shallow storage on, the importer registers the **source pixel path** for
the intensities and adds a **`biomero.zarr.shallow` MapAnnotation** that locates
the shallow result. OMERO reads pixels as usual; the viewer and later transfers
use the annotation to find the labels.
**Keep the source, retained labels and their references together in retention
and backup policy.** The shallow folder alone is incomplete.

## Workflow input: reuse, reconstruct or export

A workflow always receives full input in its requested format; it never
resolves shallow references itself.

```{mermaid} ../_diagrams/shallow-workflow-input.mmd
```

An existing Zarr in the requested format is reused; a shallow result is
reconstructed; anything else is exported from OMERO. With shallow storage on,
a reused Zarr or an eligible fresh export is registered as the **canonical**
input; a format-mismatch export or TIFF input is used once and never
registered. See {ref}`canonical input <shallow-canonical-details>` for
what registration records.

(shallow-output-handling)=
## Which results are shallowed

| Condition | Handling |
| --- | --- |
| Shallow storage disabled | Full result |
| The run declares its labels as derived from the input (RO-Crate) | Shallow if the format, layout and semantic guards pass and the RO-Crate does not inventory removed arrays; no pixel comparison |
| The administrator marks the workflow as not changing its input ({ref}`setting <shallow-zarr-admin>`) | Shallow if the format, layout and semantic guards pass; no pixel comparison |
| Neither | Compare the smallest compatible stored pyramid level with the source; keep the result full unless it matches |

Comparing full-resolution pixels while the user waits more than doubled the
analysis time in acceptance tests, so BIOMERO compares a small pyramid level.
This is BIOMERO's deduplication approximation, not proof of full-resolution
equality. That is acceptable because only BIOMERO's own copies are pruned and workflows
should not change their input pixels. Shallowing runs on the HPC cluster or on
the importer ({doc}`admin guide <../sysadmin/remote-shallower>`); declarations,
the comparison algorithm and recovery are in the
{ref}`technical details <shallow-output-details>`.

(reconstruct-shallow-zarr-on-disk)=
(shallow-reconstruct-standalone)=
## Reconstructing a standalone result

The [reconstruction recipe](https://github.com/NL-BioImaging/BIOMERO.shallower#reconstruct-a-full-zarr)
creates a self-contained Image or Plate at a **new destination** from its
referenced source and retained labels. It preserves the Zarr format and leaves
OMERO registrations unchanged. Keep all referenced stores available and allow
enough disk space for the full copy.

(shallow-results-measured)=
## Results: measured benefits and costs

One cell-segmentation workflow ran on three Plates from 384-well screens (9
fields per well, 2 channels, Z = 1, T = 1, 2008 × 2008 uint16) in our
acceptance environment, one run at a time. **Full** started from a Zarr v3
source and kept the full result; **remote shallow** started from a Zarr v2
source and shallowed on the cluster, using the
{ref}`Skip original-pixel comparison <shallow-zarr-admin>` setting. The
workflow writes Zarr v2, so every result is v2.

| Plate | Wells | Images | n per configuration | Full result | Shallow result | Saving |
| --- | --- | --- | --- | --- | --- | --- |
| Small | 2 | 18 | 9 | 0.164 GB | 0.026 GB | 84.5% |
| Medium | 94 | 846 | 3 | 7.90 GB | 1.29 GB | 83.7% |
| Large | 316 | 2,844 | 3 | 26.44 GB | 2.77 GB | 89.5% |

Results are retained compressed Zarr data, excluding the shared source and
non-Zarr output; sizes were identical in every run; GB is decimal.

[![Mean minutes of result handling and the remote shallower job for full and remote-shallow results on the Small, Medium and Large Plates, with the 95% confidence interval of the mean per-run sum of these steps and the individual run sums.](../_static/figures/shallow-steps-1.8.0.svg)](../_static/figures/shallow-steps-1.8.0.svg)

*Steps that shallow storage changes: result handling and the remote shallower
job. Bars are mean minutes per step over n runs; the error bar is the
Student-t 95% CI of the mean per-run sum; dots are individual run sums. Mean
(95% CI), full versus remote shallow: Small 1.6 (1.5–1.8) versus 1.6
(1.3–1.8) min, Welch t-test p = 0.54; Medium 62.4 (24.6–100.3) versus 47.1
(38.1–56.1) min, p = 0.22; Large 278.4 (234.4–322.3) versus 265.5
(249.0–281.9) min, p = 0.34.*

**Shallow storage did not make runs significantly slower.** Its extra remote
shallower job is largely offset by shorter result handling: across those two
steps the times did not differ significantly on any Plate (p = 0.54, 0.22,
0.34). Part of the full runs' longer result handling is a label search that is
a known inefficiency; without it the difference is still not significant
(p = 0.42, 0.55, 0.19), although on the Large Plate the shallow steps took
about 18 min (7%) longer on average. The
{ref}`total run time <shallow-total-runtime>`, including analysis and input
preparation, is in the technical details.
