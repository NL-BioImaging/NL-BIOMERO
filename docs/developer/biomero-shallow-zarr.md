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
own provenance. Storage is saved on the shared filesystem, without deleting the
source or suppressing result registration.

(shallow-why)=
## Why BIOMERO shallows results

BIOMERO gives a workflow one input folder and collects its results only from
one output folder: inputs are never read back as outputs. Reusable workflows
such as Bilayers and BIAFLOWS work this way. Fractal tasks normally write into
their input Zarr, so when they are packaged for BIOMERO (for example as
Bilayers workflows) they are pointed at the output folder instead. With
OME-Zarr this means the output usually repeats the input pixels next to what
the workflow produced, such as a new `labels/` group, so that it is valid on
its own. BIOMERO prepares the input, collects the output and stores both, so it
knows where the repeated pixels came from and can avoid storing them twice. For large Plates and repeated runs this saves most
of the result storage; see {ref}`the measurements <shallow-results-measured>`.

- **Only BIOMERO's own copies are shallowed.** Shallowing applies to managed
  storage written by BIOMERO (the importer's and analyzer's processed and
  analyzed data), never to original acquisition data. Workflows are not
  expected to clean up their own output.
- **A shallow result stays usable.** OMERO reads the source pixels through the
  registered path, the viewer reconstructs labels from the result reference,
  and a result can be {ref}`reconstructed <shallow-reconstruct-standalone>` as a
  full Zarr for a new workflow or for export outside BIOMERO.
- **The comparison is a deliberate trade-off.** Comparing full-resolution
  pixels while the user waits for the result more than doubled the analysis
  time in acceptance tests. BIOMERO therefore compares the smallest compatible
  stored pyramid level. This is acceptable because only BIOMERO-produced copies
  are pruned and workflows should not change their input pixels; exact checks
  belong in background work, not in the result path.
- **Workflows can declare what they did.** A run-bound RO-Crate output
  declaration, or the administrator's per-workflow setting, states that the
  outputs are linked to their source, so BIOMERO can skip the pixel comparison
  (see {ref}`Output handling and comparison <shallow-output-handling>`).
- **The format is interim.** It is a BIOMERO-private representation, not
  OME-NGFF RFC-8 (collections); it is expected to change when RFC-8 is
  available.
- **A shallow result is deliberately not a valid OME-Zarr until it is
  reconstructed.** Its duplicate image arrays and their `multiscales` metadata
  are removed, so a generic reader fails on it instead of showing pixels.
  Keeping the array metadata and dropping only the chunk files would pass
  OME-NGFF validators, but readers would then silently return blank images,
  and BIOMERO could mistake such a result for a canonical input. That variant
  is deferred to the RFC-8 work.

## On disk: shallow off versus on

**Example: one 2D v2 Image, unchanged intensities, one new `cells` label.**
The directory contents below represent the same analysis result.
**The two comparisons use grey borders for Shallow OFF and purple for Shallow
ON.** Here, fills describe contents: blue pixels, green labels, yellow
reference/provenance metadata.

```{raw} html
:file: ../_includes/shallow-file-trees.html
```

**The blue folders disappear from the result:** full-resolution image
chunks and their pyramid arrays. The original source retains those pixels.
**Green is added by the workflow, not by the shallower:** those label files
remain in both result formats. A shallow result gains the manifest
`.biomero-shallow.json` and a record `.biomero-import-storage.json`, and, when
the helper shallowed it on HPC, the operation report
`.biomero-shallow-report.json`. `.zattrs` loses `multiscales` and gains a
`biomero` pointer to the shallow manifest. Every `.biomero*` file is described
in the [BIOMERO file reference](biomero-files.md).
These edits affect the returned image metadata; the source is unchanged by
shallowing. Other output files, such as CSV measurements, remain.

The file `0.0` is an example pixel chunk; `…` stands for further chunk files.
Blank rows on the right align the retained labels; they are not files.
This is a file-layout example, not a file-count or size scale. `0`, `1`, ... are
example array names; `s0`, `s1`, ... work too. A Plate repeats the image layout
under its well/field paths. V3 uses `zarr.json` in place of the v2 metadata files;
the same keep/omit/reference distinction applies.

## In OMERO: two different references

```{mermaid} ../_diagrams/shallow-references.mmd
```

The importer creates a new result Image or Plate in both cases. With shallow
storage on, it registers the **source pixel path** for primary intensities and
adds a **`biomero.zarr.shallow` MapAnnotation** locating the shallow result and
its references. The viewer and later transfers use that result reference to
find labels and reconstruct the collection.

**PixelBuffer does not need to interpret the shallow manifest:** it reads the
source path already registered by the importer. Label-backed mask Images and
the optional Plate preview similarly register their retained label paths.
{ref}`Preview controls <plate-mask-preview>`.

The manifest `.biomero-shallow.json` records the image and label nodes, the
omitted arrays, the source storage bindings and the decision basis, and the
measured identities when comparison was used. The operation report
(`.biomero-shallow-report.json`, remote shallowing only) records the decision,
input snapshot and tool provenance, and remote receipts bind it to the expected
helper run. The [file reference](biomero-files.md) lists which component writes
and reads each file, its schema, and whether it can be deleted.

Source indexing is separate: canonical-source annotations
(`biomero.zarr.source` / `biomero.zarr.plate-source`) record the reusable input.
Their detailed identities are kept in a canonical marker file: inside a
canonical Zarr that BIOMERO promoted, or in a
{ref}`sidecar <canonical-sidecar>` for a Zarr indexed in place.
This is metadata, not another pixel copy.
**Keep the source, retained labels and their references together in retention
and backup policy.** The shallow folder alone is incomplete.

## Workflow input: reuse, reconstruct or export

The workflow receives full input in its requested format. It does not resolve
BIOMERO shallow references itself.

```{mermaid} ../_diagrams/shallow-workflow-input.mmd
```

**Reconstruction** assembles a temporary full Zarr from the source and all
retained/referenced labels. **Export** reads the selected OMERO pixel view; it
does not reconstruct the shallow result's full label collection. A format
mismatch uses export and leaves the original canonical registration unchanged.

### What registering or promoting a canonical Zarr entails

A **canonical Zarr** is the stable managed source bound to a workflow input.
Its locator, generation and image semantics can be recorded without hashing
original pixels. Comparison fingerprints are calculated only when needed;
source-linked handling does not require an otherwise unused fingerprint.
Yellow steps below mark pixel reads.

```{mermaid} ../_diagrams/shallow-canonical.mmd
```

| Starting point | Pixel calculation | What canonical registration changes |
| --- | --- | --- |
| Existing authoritative backing Zarr | Original-image hashing is deferred until comparison needs it; labels retain their separate policy | Records source binding and semantics in place; no new pixel copy |
| Eligible fresh OMERO export | Full-resolution source/export verification remains a separate promotion check | Commits the verified export to stable managed canonical storage and attaches source records |
| Current comparison fingerprint already cached | Reuses that fingerprint for the same source generation and compatible resolution | Records the workflow input snapshot; no repeated source hash |
| Old or missing comparison profile | Local importer reads the same authoritative backing Zarr when comparison is needed | Replaces the cached record with the current profile; no export, copy or reimport |

Only the matching generation is reused. A temporary format-mismatch export or
TIFF conversion input is not promoted. Failed indexing/promotion leaves the
full workflow input usable without deduplication for that selection. Missing
dependencies of a shallow input must be resolved before it can be reconstructed.
Old records are detected as stale, never relabelled as current fingerprints.
There is one current cache rather than parallel legacy and pyramid identities.
The remote helper uses current cached fingerprints; it cannot refresh them from
the authoritative managed store. Missing/stale fingerprints keep the remote
result full so the importer can compare and cache from the actual source.
Post-analysis HPC input copies are not authoritative comparison sources.

(shallow-output-handling)=
## Output handling and comparison

The decision order is:

| Condition | Handling |
| --- | --- |
| Shallow storage disabled | Full results, without deduplication-only hashing or pruning |
| Enabled, usable run-bound RO-Crate label output declaration | Automatically use the known input as image background; no original-pixel comparison or admin approval |
| No usable declaration, workflow setting enabled | Use the same source-linked route under the recorded workflow policy |
| Neither | Compare compatible stored pyramid pixels; unsupported or unmatched results stay full |

The administrator setting is
`[UI] original_pixels_not_required_workflows`; see the
{ref}`admin controls <shallow-zarr-admin>`.
It is independent of automatic RO-Crate handling and input-format selection.
No Bilayers output-preservation preset is inferred.

Supported declarations connect the run's input and label-level `result` with
the output parameter's `exampleOfWork` and the crate's `hasPart`. The execution
record supplies the managed source binding. A root-level Zarr pointer alone
does not identify which image arrays are derived. Cheap format, layout and
semantic guards still apply; missing or ambiguous evidence falls through to
the setting or comparison. The supported result includes the enclosing image
and label datasets; bare labels-only materialization is not implemented.
Additional derived stores and workflow output sidecar files are retained.

The original RO-Crate is retained. If its graph explicitly inventories an array
or label subtree that shallowing would remove, the artifact stays full rather
than leaving stale file claims or rewriting an arbitrary graph. For supported
label-output declarations, the retained crate describes the produced labels
and the committed shallow manifest records the managed-source relationships.

Each binding records whether it used `ro-crate-output`, `workflow-setting` or
`pixel-comparison`. Source-linked decisions do not invent a pixel fingerprint
or claim that returned original pixels were measured.

| Route | Order |
| --- | --- |
| Shallow off | Workflow → full ZIP → transfer → full result registration |
| Shallow on, remote | Workflow → HPC output handling/comparison → ZIP → transfer → receipt validation or local comparison → registration |
| Shallow on, local | Workflow → full ZIP → transfer → importer output handling/comparison → registration |

| Responsibility | Implementation |
| --- | --- |
| Pixel traversal and codes | [ISCC-BIO](https://github.com/bio-codes/iscc-bio) `generate_biocode(planes)`; decoded numerical planes from a stored level, without the high-level file/store checksum |
| Comparison policy | BIOMERO selects the coarsest compatible stored image level, retains all C/Z/T coverage and checks full-image and selected-level semantics; labels use full resolution |
| Equality decision | Matching current profiles, code lengths, Instance-Codes and semantic guards; dataset path spelling is provenance, not an equality key |
| Storage, transactions and references | BIOMERO.shallower; shared contracts from biomero-schema |
| HPC orchestration and OMERO registration | BIOMERO core/scripts and BIOMERO.importer, respectively |

The pixel API's composite ISCC-SUM and similarity-oriented Data-Code are
recorded but **do not authorize removal**. No raw file-tree checksum or rendered
thumbnail is calculated. Numerical planes follow IMAGEWALK Z → C → T traversal
with upstream canonical pixel encoding. A single-level image uses full
resolution; compatible stored levels require matching dimensions, dtype, axes
and transformations without omitting channels, Z slices or timepoints.

Selected-level byte equality is exact. Inferring unchanged full-resolution
pixels from a smaller pyramid is **BIOMERO's deduplication approximation**,
not a full-resolution equality proof or perceptual ISCC matching. Workflows
must return internally consistent pyramids. The
[shared comparison contract](https://nl-bioimaging.github.io/biomero-schema/pixel-identity/)
defines profile fields, code lengths, reproducibility versions and scientific
scope; it is the canonical algorithm reference.

| Condition | Action |
| --- | --- |
| Shallow storage disabled; ordinary upload; TIFF result | No shallow operation |
| Input/output Zarr profiles differ | Keep full; check format metadata before pixel hashing |
| Eligible collection with a source-linked decision or matching image fingerprints | Omit returned original-image pyramids; reference matching inherited labels; retain new/changed labels |
| Comparison required but fingerprints differ, or source/layout binding is unsupported or ambiguous | Keep the full collection |
| Invalid receipt, missing referenced source or unresolved transaction | Stop and preserve evidence for recovery; absent pixels cannot be treated as a full result |

Pruning uses same-filesystem moves and a rollback journal before committing the
manifest. Source pixels remain untouched. See [configuration and recovery](../sysadmin/remote-shallower.rst).

(reconstruct-shallow-zarr-on-disk)=
(shallow-reconstruct-standalone)=
## Reconstructing a standalone result

The [reconstruction recipe](https://github.com/NL-BioImaging/BIOMERO.shallower#reconstruct-a-full-zarr)
creates a self-contained Image or Plate at a **new destination**, using its
referenced source and retained labels. It preserves v2/v3 format and leaves
OMERO registrations unchanged. Keep all referenced stores available and allow
enough disk space for the full copy.

(shallow-results-measured)=
## Results: measured benefits and costs

The question is whether shallow storage costs the user noticeably more run
time. In these measurements it did not: shallow results retained **83.7-89.5%
less Zarr data** and were not slower. The trade-off is
interoperability: a shallow result is fully usable only under BIOMERO's control
({ref}`see above <shallow-why>`) and must be
{ref}`reconstructed <shallow-reconstruct-standalone>` for use elsewhere.

One cell-segmentation workflow ran on three Plates from 384-well screens in our
acceptance environment with the released components, one run at a time. Every
Plate has 9 fields per well, 2 channels (DAPI, FITC), Z = 1, T = 1 and
2008 × 2008 uint16 images; the pixel size is 0.345 in the NGFF scale (the
stores do not record its unit).

| Plate | Wells | Images |
| --- | --- | --- |
| Small | 2 (A1, B1) | 18 |
| Medium | 94, from the same screen as Small | 846 |
| Large | 316, from a different screen | 2,844 |

**Full** starts from a Zarr v3 source and keeps the full result; **remote
shallow** starts from a Zarr v2 source, with canonical input and remote
shallowing. The workflow reads and writes Zarr v2 only, so every result is Zarr
v2; the configurations differ in source format as well as in shallowing. The
shallow runs used the workflow's {ref}`Skip original-pixel comparison
<shallow-zarr-admin>` setting, so they include no pixel comparison cost.
Elapsed time runs from submission until the result is registered in OMERO; the
table gives the mean, the sample SD and the Student-t 95% confidence interval
of the mean. Storage counts retained compressed Zarr data, excluding the shared
source and non-Zarr output; it was the same in every run. GB is decimal.

| Plate | Configuration | n | Mean elapsed | SD | 95% CI | Retained Zarr storage | Storage saving |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Small | Full, v3 source | 9 | 6.8 min | 0.3 min | 6.5-7.0 min | 0.164 GB | |
| Small | Remote shallow, v2 source | 9 | 6.8 min | 0.8 min | 6.2-7.3 min | 0.026 GB | 84.5% |
| Medium | Full, v3 source | 3 | 154.8 min | 15.9 min | 115.3-194.4 min | 7.90 GB | |
| Medium | Remote shallow, v2 source | 3 | 135.4 min | 7.3 min | 117.3-153.6 min | 1.29 GB | 83.7% |
| Large | Full, v3 source | 3 | 537.0 min | 9.7 min | 512.9-561.1 min | 26.44 GB | |
| Large | Remote shallow, v2 source | 3 | 506.6 min | 9.7 min | 482.5-530.7 min | 2.77 GB | 89.5% |

[![Mean elapsed time per stage for full and remote-shallow results on the Small, Medium and Large Plates, with the 95% confidence interval of the mean total and the individual run totals.](../_static/figures/shallow-timings-1.8.0.svg)](../_static/figures/shallow-timings-1.8.0.svg)

*Elapsed time from submission to registered result. Bars are mean minutes per
stage over n runs; the error bar is the Student-t 95% CI of the mean total;
dots are individual run totals. Mean total (95% CI) per Plate, full (v3 source)
versus remote shallow (v2 source): Small 6.8 (6.5–7.0) versus 6.8 (6.2–7.3)
min; Medium 154.8 (115.3–194.4) versus 135.4 (117.3–153.6) min; Large 537.0
(512.9–561.1) versus 506.6 (482.5–530.7) min.*

[![Mean minutes of result handling and the remote shallower job for full and remote-shallow results on the Small, Medium and Large Plates, with the 95% confidence interval of the mean per-run sum of these steps and the individual run sums.](../_static/figures/shallow-steps-1.8.0.svg)](../_static/figures/shallow-steps-1.8.0.svg)

*Steps that shallow storage changes: result handling and the remote shallower
job. Bars are mean minutes per step over n runs; the error bar is the
Student-t 95% CI of the mean per-run sum of these two steps; dots are
individual run sums. Mean sum (95% CI) per Plate, full (v3 source) versus
remote shallow (v2 source): Small 1.6 (1.5–1.8) versus 1.6 (1.3–1.8) min,
Welch t-test p = 0.54; Medium 62.4 (24.6–100.3) versus 47.1 (38.1–56.1) min,
p = 0.22; Large 278.4 (234.4–322.3) versus 265.5 (249.0–281.9) min,
p = 0.34.*

- **Run time.** Shallow storage did not make runs slower. Its extra remote
  shallower job is offset by shorter result handling: across those two steps,
  the run times did not differ significantly on any Plate (Welch t-test,
  p = 0.54, 0.22 and 0.34 for the Small, Medium and Large Plates; n = 9, 3 and
  3 runs per configuration). The total times also did not differ, except on
  the Large Plate, where the full runs spent about 21 min longer preparing
  their input because of the v3 source.
- **Where the time goes.** Analysis execution is the same for both, on the
  same Zarr v2 input. It is about half of the total run time on the Small
  Plate, 40-50% on the Medium Plate and only about 30% on the Large Plate;
  data movement and result handling take most of the rest. Input preparation and transfer differ because of the
  source format, not because of shallow storage: a v3 source is first exported
  from OMERO to a new v2 store, while a v2 source is zipped directly from the
  existing store (with or without shallow storage; shallow storage adds
  canonical indexing). This accounts for about 7 and 21 min on the Medium and
  Large Plates. Shallow storage's own gain is shorter result handling
  (37 versus 62 min and 169 versus 278 min), because fewer files are returned
  and extracted, and shallowing adds the remote shallower job (10 and 97 min).
- **Label search.** The full-result import searches the whole extracted result
  store recursively for label stores (9 and 31 min on the Medium and Large
  Plates), while shallow results reach the importer with a manifest and skip
  that search. This is a known inefficiency of the full-result import, not a
  cost inherent to full storage
  ([BIOMERO.shallower#22](https://github.com/NL-BioImaging/BIOMERO.shallower/issues/22),
  [biomero-scripts#129](https://github.com/NL-BioImaging/biomero-scripts/issues/129)).
- **Slurm cost.** Both configurations run the same analysis job (18 CPUs,
  64 GB memory requested, one GPU slice; about 19 and 47 allocated CPU-hours
  and 1.0-1.1 and 2.6 GPU-slice hours on the Medium and Large Plates).
  Shallowing adds one small CPU job with 2 CPUs and 1 GB memory and no GPU:
  0.34 and 3.22 allocated CPU-hours.

A first run per configuration, made alongside the other configurations while
the shared storage was busy, was slower and is excluded. Times depend on the
Slurm queue (waits were seconds here) and especially on the load on shared
storage. One Large full run, the slowest (547.6 min), had an extra storage scan
running during it; it stays in the statistics, and without it the full mean is
531.7 min, which does not change the conclusion. Verification and cleanup by
the test harness are not included.

[Data](../_figures/data/shallow-plate-timings-1.8.0.json) and
[reproduction instructions](../_figures/README.txt) keep the per-run totals,
stages, result-handling steps and Slurm allocations.
