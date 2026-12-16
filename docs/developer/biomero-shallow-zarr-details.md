# Shallow OME-Zarr: technical details

```{raw} html
<style>
.wy-nav-content { max-width: 1100px; }
.wy-table-responsive table { width: 100%; table-layout: fixed; }
.wy-table-responsive table td, .wy-table-responsive table th { white-space: normal; }
.wy-table-responsive code { overflow-wrap: anywhere; }
</style>
```

Supplement to [Working with shallow OME-Zarr results](biomero-shallow-zarr.md):
the records BIOMERO keeps, canonical input, output decisions and comparison,
and the full run-time measurements.

## Records and references

The manifest `.biomero-shallow.json` records the image and label nodes, the
omitted arrays, the source storage bindings, the decision basis and, when
comparison was used, the measured identities. The operation report
(`.biomero-shallow-report.json`, remote shallowing only) records the decision,
input snapshot and tool provenance; remote receipts bind it to the expected
helper run. In the result's `.zattrs`, `multiscales` is replaced by a `biomero`
pointer to the manifest. The [file reference](biomero-files.md) lists which
component writes and reads each file, its schema, and whether it can be deleted.

PixelBuffer does not interpret the manifest: it reads the source path the
importer registered. Label-backed mask Images and the optional Plate preview
register their retained label paths ({ref}`preview controls <plate-mask-preview>`).

Source indexing is separate: canonical-source annotations
(`biomero.zarr.source` / `biomero.zarr.plate-source`) record the reusable input.
Their detailed identities are kept in a canonical marker file inside a
canonical Zarr that BIOMERO promoted, or in a
{ref}`sidecar <canonical-sidecar>` for a Zarr indexed in place. This is
metadata, not another pixel copy.

(shallow-canonical-details)=
## Canonical input

A **canonical Zarr** is the stable managed source bound to a workflow input.
Its locator, generation and image semantics are recorded without hashing
original pixels; comparison fingerprints are calculated only when needed.
Yellow steps below mark pixel reads.

```{mermaid} ../_diagrams/shallow-canonical.mmd
```

| Starting point | Pixel calculation | What canonical registration changes |
| --- | --- | --- |
| Existing authoritative backing Zarr | Original-image hashing is deferred until comparison needs it; labels retain their separate policy | Records source binding and semantics in place; no new pixel copy |
| Eligible fresh OMERO export | Full-resolution source/export verification remains a separate promotion check | Commits the verified export to stable managed canonical storage and attaches source records |
| Current comparison fingerprint already cached | Reuses that fingerprint for the same source generation and compatible resolution | Records the workflow input snapshot; no repeated source hash |
| Old or missing comparison profile | Local importer reads the same authoritative backing Zarr when comparison is needed | Replaces the cached record with the current profile; no export, copy or reimport |

A record whose store is missing is never reused or put in the input
snapshot: the transfer exports again and, when the storage root is mounted,
promotes a new store that replaces the record; otherwise that run keeps full
results. Canonical copies that nothing uses are removed with an admin script
({ref}`managing canonical storage <managing-canonical-storage>`). It counts as
uses the OMERO shallow references, shallow manifests on any managed root,
canonical records on other objects and the recorded inputs of unfinished
workflows, much like Docker counts containers before it prunes an image.

Only the matching generation is reused. A temporary format-mismatch export or
TIFF conversion input is not promoted, and failed indexing leaves the input
usable without deduplication. Reconstruction assembles a temporary full Zarr
from the source and all retained labels; export reads the selected OMERO pixel
view and does not reconstruct the full label collection. Old records are
detected as stale, never relabelled as current. The remote helper uses current
cached fingerprints and cannot refresh them; missing or stale fingerprints keep
the remote result full so the importer can compare and cache from the source.

(shallow-output-details)=
## Output declarations and comparison

| Route | Order |
| --- | --- |
| Shallow off | Workflow → full ZIP → transfer → full result registration |
| Shallow on, remote | Workflow → HPC output handling/comparison → ZIP → transfer → receipt validation or local comparison → registration |
| Shallow on, local | Workflow → full ZIP → transfer → importer output handling/comparison → registration |

**Declarations.** A supported run-bound RO-Crate declaration is a run that
lists label nodes of the returned store as its results and binds exactly one
run input by file name, ignoring a Zarr or TIFF extension, as the run crates of
[fair-metadata-integration](https://github.com/NL-BioImaging/fair-metadata-integration)
do; the exact conditions are in the BIOMERO.shallower
[output handling](https://nl-bioimaging.github.io/BIOMERO.shallower/#output-handling-and-comparison)
documentation. The execution record supplies the managed source
binding. A root-level Zarr pointer alone does not identify which arrays are
derived. Cheap format, layout and semantic guards still apply; missing or
ambiguous evidence falls through to the administrator setting
(`[UI] original_pixels_not_required_workflows`) or to comparison. The original
RO-Crate is retained; if it explicitly inventories an array that shallowing
would remove, the result stays full. Each binding records whether it used
`ro-crate-output`, `workflow-setting` or `pixel-comparison`; source-linked
decisions do not invent a pixel fingerprint. Shallowing handles a result that
contains an enclosing image with its produced label datasets; a bare
labels-only output is not materialized into a full result.

**Comparison.** BIOMERO selects the coarsest compatible stored image level
(matching dimensions, dtype, axes and transformations; full resolution for a
single-level image), keeps all C/Z/T coverage and checks full-image and selected-level semantics;
labels use full resolution. Pixel codes come from
[ISCC-BIO](https://github.com/bio-codes/iscc-bio) `generate_biocode(planes)`
over decoded numerical planes in IMAGEWALK Z → C → T order. Matching current
profiles, code lengths, Instance-Codes and semantic guards decide equality; the
composite ISCC-SUM and Data-Code are recorded but **do not authorize removal**.
Selected-level equality is exact; inferring unchanged full-resolution pixels
from it is **BIOMERO's deduplication approximation**, so workflows must return
internally consistent pyramids. The
[shared comparison contract](https://nl-bioimaging.github.io/biomero-schema/pixel-identity/)
is the canonical algorithm reference.

| Condition | Action |
| --- | --- |
| Shallow storage disabled; ordinary upload; TIFF result | No shallow operation |
| Input/output Zarr profiles differ | Keep full; check format metadata before pixel hashing |
| Eligible collection with a source-linked decision or matching image fingerprints | Omit returned original-image pyramids; reference matching inherited labels; retain new/changed labels |
| Comparison required but fingerprints differ, or source/layout binding is unsupported or ambiguous | Keep the full collection |
| Invalid receipt, missing referenced source or unresolved transaction | Stop and preserve evidence for recovery; absent pixels cannot be treated as a full result |

BIOMERO.shallower handles storage, transactions and references (shared
contracts in biomero-schema); BIOMERO core, scripts and the importer handle HPC
orchestration and OMERO registration. Pruning uses same-filesystem moves and a
rollback journal before committing the manifest; source pixels remain
untouched. See [configuration and recovery](../sysadmin/remote-shallower.rst).

(shallow-total-runtime)=
## Total run time

The same runs as in the
{ref}`measured results <shallow-results-measured>`, from submission until the
result is registered in OMERO.

[![Mean elapsed time per stage for full and remote-shallow results on the Small, Medium and Large Plates, with the 95% confidence interval of the mean total and the individual run totals.](../_static/figures/shallow-timings-1.8.0.svg)](../_static/figures/shallow-timings-1.8.0.svg)

*Bars are mean minutes per stage over n runs; the error bar is the Student-t
95% CI of the mean total; dots are individual run totals. Mean total (95% CI),
full (v3 source) versus remote shallow (v2 source): Small 6.8 (6.5–7.0) versus
6.8 (6.2–7.3) min, Welch t-test p = 0.88; Medium 154.8 (115.3–194.4) versus
135.4 (117.3–153.6) min, p = 0.16; Large 537.0 (512.9–561.1) versus 506.6
(482.5–530.7) min, p = 0.02.*

- **Analysis is a minority of the time:** about half on the Small Plate, 40–50%
  on the Medium Plate and about 30% on the Large Plate. It is identical in both
  configurations, on the same Zarr v2 input.
- **The source format explains most of the Large difference.** A v3 source is
  first exported from OMERO to a new v2 store; a v2 source is zipped directly
  from the existing store, with or without shallow storage. That accounts for
  about 7 min on the Medium Plate and about 21 of the 30 min on the Large
  Plate, the only total that differed significantly (p = 0.02).
- **Label search.** The full-result import searches the whole extracted store
  for label stores (9 and 31 min); shallow results arrive with a manifest and
  skip it. This is a known import inefficiency; without it the result-handling
  and remote-shallower steps still did not differ significantly (p = 0.42,
  0.55, 0.19)
  ([BIOMERO.shallower#22](https://github.com/NL-BioImaging/BIOMERO.shallower/issues/22),
  [biomero-scripts#129](https://github.com/NL-BioImaging/biomero-scripts/issues/129)).
- **Slurm cost.** Shallowing adds one small CPU-only job: 0.34 and 3.22
  allocated CPU-hours, against about 19 and 47 for the analysis job.

A first run per configuration, made while the shared storage was busy, was
slower and is excluded; one Large full run had an extra storage scan running
and is kept. Times depend on the Slurm queue and especially on shared-storage
load. [Data](../_figures/data/shallow-plate-timings-1.8.0.json) and
[reproduction instructions](../_figures/README.txt) keep the per-run values.
