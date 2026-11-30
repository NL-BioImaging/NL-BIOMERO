Shallow OME-Zarr Storage
========================

Shallow storage avoids keeping another copy of original image pixels in
eligible OME-Zarr workflow results. BIOMERO retains derived images, labels and
workflow output sidecar files, and references the known input already in managed storage. It selects
this route from usable output declarations, an administrator's workflow policy
or a compatible pixel comparison. Original source data remains unchanged.

The matched component releases support OME-Zarr 0.4 / Zarr v2 and OME-Zarr
0.5 / Zarr v3 Images and Plates. Existing managed stores keep their format;
upgrading does not rewrite them. Shallow results reconstruct in their source
format, including retained labels.

The demo's Leica, Incucyte database and Incucyte archive preprocessing routes
all create new stores with ``extra_params.outputformat=omezarr04``. Workflow
inputs default to ``0.4`` / v2. Administrators can enable **Zarr v3 input
(OME-Zarr 0.5)** per native Zarr workflow in Settings; this saves the JSON list
``[UI] zarr_v3_workflows``. Descriptor style does not restrict this choice;
TIFF conversion always uses v2. Save
Settings applies to new runs without Slurm Init or a container restart.

The web app passes its choice through the existing ``OME-Zarr_version`` script
input. Matching formats reuse the backing store directly. A mismatch skips
canonical reuse and uses the normal OMERO exporter with the requested format.
The existing canonical stays unchanged, and this run retains full results
without canonical matching. No second canonical copy is created.

Matching shallow inputs still reconstruct their original pixels and managed
labels. For a format mismatch, the normal exporter exports the selected OMERO
Image or Plate pixels; it does not reconstruct all inherited label layers.
Returned data in a different format from its canonical source stays full;
the shallower checks format compatibility before pixel hashing.

The NL-BIOMERO demo enables shallow Zarr. Other deployments opt in with
``BIOMERO_SHALLOW_ZARR=true``. Remote processing is then the default; set
``BIOMERO_REMOTE_SHALLOW_ZARR=false`` for local importer processing instead.
Without shallow Zarr enabled, the remote setting has no effect.

Remote processing is recommended when Slurm is available. Eligible results are
shallowed before the return archive is created, reducing return data and moving
comparison work to a CPU-only Slurm helper. It uses current cached source
fingerprints or source-linked output metadata. If a comparison needs a missing
or stale fingerprint, the result travels in full; the importer reads the actual
managed source, refreshes its cache and performs the comparison locally.

.. note::
   **Summary for system administrators:**

   * Requires :doc:`analyzer-importer-admin` and ``IMPORTER_ENABLED=true``.
   * Enable with ``BIOMERO_SHALLOW_ZARR=true``; set it to ``false`` to stop
     shallowing new results. Existing shallow results still need their sources.
   * Remote processing is the recommended default. It reduces transfer volume
     and importer work at the cost of a CPU-only HPC helper job.
   * Run Slurm Init after upgrading, and configure the helper resources if
     needed. This is the normal post-upgrade initialization step and installs
     the helper image of the installed shallower package together with the
     other workflow images when importer, shallow storage and remote processing
     are all enabled.
   * Keep source storage available. This feature reduces duplicate result data;
     it does not replace backups or enable detached execution.

Existing feature switches remain independent:

.. list-table:: Feature scope
   :header-rows: 1
   :widths: 35 65

   * - Switch
     - Effect
   * - ``IMPORTER_ENABLED``
     - Selects in-place result import; false uses classic result upload.
   * - ``BIOMERO_SHALLOW_ZARR``
     - Enables canonical indexing and new shallow results. False keeps full
       results; existing shallow inputs can still be reconstructed from their
       sources with the required dependencies installed.
   * - ``BIOMERO_REMOTE_SHALLOW_ZARR``
     - Within enabled shallow storage, selects remote processing (default true)
       or local importer processing (false). It cannot enable shallow storage.
   * - ``BIOMERO_DETACHED_WORKFLOWS``
     - Selects background execution independently of storage and result-import
       recovery. See :doc:`detached-workflows`.
   * - ``BIOMERO_ZARR_VIEWER_ENABLED``
     - Controls the web viewer independently of storage and execution.
       See :doc:`zarrviewer`.

Lifecycle overview
------------------

Only derived workflow results are shallowed. The managed source remains
unchanged and must remain available. This diagram shows the Zarr workflow path;
non-Zarr results continue through their usual import path.

.. mermaid::

   flowchart TD
       A["Existing managed Zarr"] --> C["Full source Zarr<br/>Retained unchanged"]
       B["Non-Zarr input"] -->|"Create reusable Zarr"| C
       C --> I["Record source binding<br/>Reuse current fingerprints when available"]
       I --> T["Transfer full Zarr to HPC"]
       T --> H["Workflow produces images and labels"]
       H --> Q{"Where is eligibility checked?"}
       Q -->|"Remote"| R["On HPC, before ZIP and transfer"]
       Q -->|"Local"| L["In importer, after full transfer"]
       R --> V{"Output declaration, workflow policy<br/>or compatible pixel match?"}
       L --> V
       I -. "Run-bound source metadata" .-> V
       V -->|"Changed or uncertain"| F["Keep full result"]
       V -->|"Eligible"| S["Shallow result<br/>Use managed original image<br/>Keep derived results and references"]
       F --> O["Register results in OMERO"]
       S --> O
       C -. "PixelBuffer reads source pixels" .-> O
       S -. "Label views read retained labels" .-> O
       S --> M["Reconstruct on demand"]
       C --> M
       M --> Z["Full, self-contained OME-Zarr<br/>Source pixels and result labels"]
       Z -->|"Next Zarr workflow"| T

In remote mode, transfer follows the eligibility decision: eligible results
travel shallow; other results travel in full. New or changed labels are retained;
unchanged inherited labels may also be referenced instead of duplicated.

Usable RO-Crate label outputs are interpreted automatically while shallow
storage is enabled. The declaration must bind the produced labels to the current
run and known input; a pointer to an entire Zarr root alone is insufficient.
Without usable evidence, **Skip original-pixel comparison** on the
workflow's admin card offers the same source-linked route. With neither, BIOMERO
compares the coarsest compatible stored image pyramid level, covering all
channels, Z slices and timepoints. Labels remain independently compared at full
resolution. This reduces comparison reads but is not proof of full-resolution
image equality; see the :doc:`../developer/biomero-shallow-zarr` explanation.

The supported source-linked output contains an enclosing image and its label
datasets. Additional derived stores and workflow output sidecar files are preserved. Bare labels-only
outputs are not automatically materialized; workflows requiring full stored
results must return a complete image/label collection. Neither declarations nor
workflow policies override disabled shallow storage, which performs no
deduplication-only hashing or pruning.

A shallow result is a BIOMERO-managed representation, not a self-contained
OME-Zarr for generic readers. OMERO's registered pixel paths reference the
managed source or retained labels; OMERO does not invent missing pixels.
Image Transfer reconstructs a full Zarr for subsequent Zarr workflows.
For a standalone copy on disk, see
:ref:`reconstruct-shallow-zarr-on-disk`.

Choosing local or remote shallowing
-----------------------------------

A Plate-scale comparison of full v3 and remote-shallow v2 results retained
84.5%, 83.7% and 89.5% less compressed Zarr data for 18, 846 and 2,844 images,
respectively. These figures exclude the existing shared source. Choose shallow
storage to save storage, not time: from submission to registered result, the
846-image workflow took 197.7 minutes full versus 180.5 minutes remote-shallow,
and the 2,844-image workflow 613.8 versus 619.7 minutes, one run each. The
shallow runs used **Skip original-pixel comparison**, so these timings exclude
pixel-comparison cost. Shallow results spend less time in result handling but
add canonical preparation and remote shallowing. Both 2,844-image runs
completed unattended in about 10 hours. Remote shallowing adds one small CPU job, configured in these runs
with 2 CPUs, 1 GB memory and no GPU: 0.34 allocated CPU-hours at 846 images
and 3.17 at 2,844 images. Times depend on the Slurm queue and the load on
shared storage.
See :doc:`../developer/biomero-shallow-zarr` for the phase breakdown and
measurement limits.

The following **earlier cached-input comparison** isolates local versus remote
placement more closely. Its storage scope includes non-Zarr output files and
must not be mixed with the Zarr-only figures above.

.. list-table:: Matched 846-image Plate result handling
   :header-rows: 1
   :widths: 34 28 28

   * - Measure
     - Local shallowing
     - Remote shallowing
   * - Shallow processing and validation
     - 1 h 47 min 7 s on the importer
     - 15 min 31 s total: 14 min 28 s on HPC and 1 min 3 s on the importer
   * - Return ZIP
     - 7.36 GB
     - 0.91 GB (87.6% smaller)
   * - ZIP creation and return validation
     - 9 min 32 s
     - 4 min 6 s (57% less)
   * - Additional Slurm helper allocation
     - None
     - 0.482 CPU-hours; 2 CPUs, 2 GiB memory and no GPU
   * - Final extracted result
     - 1.898 GB (77.3% below the full result)
     - 1.913 GB (77.1% below the full result; effectively equal to local)

Matched comparisons verified source pixels and labels with local and remote
shallowing on both 18-image and 846-image Plates. The 846-image comparison
reduced the shallowing-specific processing and validation time by 85.5%, while
producing equivalent final data. Both modes reduced final storage by about 77%
relative to the 8.35 GB of uncompressed files in the full return ZIP. This
comparison includes the Zarr, measurement database and retained metadata;
the 7.73 GB full Zarr alone excludes the database and is not the denominator.
Slurm accounting and billing
policies are site-specific; the allocated CPU-hours in the table provide the
portable input for estimating that cost.

The complete remote workflow finished 14 min 34 s (4.6%) faster, but unrelated
variation on the mounted storage obscured much of the stage-level saving.
End-to-end time remains dependent on storage load and the Slurm queue; the table
therefore compares the work affected directly by remote shallowing. Local
processing avoids the additional HPC helper allocation; remote processing reduces
return volume and moves verification work away from the importer. See
:doc:`../developer/biomero-shallow-zarr` for the data model and reconstruction.

Requirements and enablement
---------------------------

The demonstration stack shares ``web/slurm-config.ini`` between OMERO.biomero
and the workflow worker. ``SLURM_CONFIG_HOST_PATH`` selects this canonical
configuration in the root Compose files; deployment-scenario files mount the
same file. The INIs under ``biomeroworker/`` are alternative examples, not
additional active configurations. Feature flags belong to the deployment
environment; helper resource settings belong to the shared INI.

Install compatible BIOMERO core, scripts, importer, shallower and schema
packages. The Python package installation does not acquire the helper image
on Slurm: Slurm Init installs it. The helper image is built from the same
repository and version as the installed shallower package, which names it
itself, so the image on Slurm always matches the package. The cluster must be
able to reach the image's registry.

Set these deployment environment values:

.. code-block:: ini

   IMPORTER_ENABLED=true
   BIOMERO_SHALLOW_ZARR=true
   BIOMERO_REMOTE_SHALLOW_ZARR=true

Configure helper runtime settings under ``[SLURM]`` in the shared
``web/slurm-config.ini`` or through OMERO.biomero's admin settings. Do not supply
worker runtime overrides in Compose: they take precedence over saved INI values.

Neither the helper image nor its version is configured. Core reads the
installed image's OCI tool-version label before submitting a new helper task,
and existing tasks retain their recorded version for recovery. The importer
validates receipts against its own installed shallower package; a receipt from
another version is accepted with a warning when the installed package can still
read it. The importer has its own settings and does not read the Slurm INI.

The worker loads helper runtime settings from the shared Slurm INI.
An empty helper partition inherits the generic configured partition,
then the scheduler default; administrators can choose their CPU partition
explicitly. The helper requests no GPU. It uses its
worker count as CPUs per task and inherits global memory, time, account,
reservation, and QoS settings. Image acquisition uses the established image-pull
resource settings. Run ``SLURM_Init_environment`` before running analyses and
verify image availability with ``SLURM_check_setup``. Runtime shallowing never
downloads images. When the helper image is not installed, the workflow keeps
its full results and logs a warning to run Slurm Init; an invalid image, or a
missing image of a helper task that already started, stops result retrieval
with a setup error identifying the required image. BIOMERO also verifies the
installed helper's version and storage-format capabilities before it changes
result data; initialize and verify the helper image before retrying.

After upgrading an installation that already contains older shallow-storage
data, run ``BIOMERO Migrate Shallow Storage (Admin Only)``. Run its dry mode
first, then apply the migration after reviewing the count and estimated space
recovery. The migration updates manifests and OMERO references, consolidates
canonical registrations, and keeps a backup of the files it changes
(``.<store>.biomero-schema1-backup``) without copying image pixels. See the
:doc:`BIOMERO file reference <../developer/biomero-files>` for what these files
are.

Equivalent ``[SLURM]`` options are ``remote_shallow_zarr``,
``remote_shallower_workers``, ``remote_shallower_partition``,
``remote_shallower_mem`` and ``remote_shallower_time``. Environment
values override ini values when explicitly supplied. The demonstration keeps
runtime settings in the INI and supplies only feature flags to the worker through
the deployment environment.

Admin settings
--------------

When shallow Zarr is enabled, OMERO.biomero's admin settings show a Shallow Zarr
section. The demonstration configuration enables remote shallowing; switching it off hides the
helper fields without removing their saved values. When enabled, the section
provides worker count, partition, memory and time settings.
These fields save the worker's Slurm configuration, not the importer's separate
settings. Run Slurm Init after upgrading the shallower package, so the matching
helper image is installed.

The workflow-level **Skip original-pixel comparison** switch is independent of
these helper controls. For workflows known to leave original pixels unchanged,
it avoids comparison work per run. See :doc:`omero-biomero-admin` for its saved
configuration, Runtime timing and the full decision order.

When comparison is needed, old or missing source fingerprints are refreshed
from the existing managed backing Zarr and cached for later runs. This does not
export, copy or reimport the source, and there is one current comparison cache.
The HPC helper does not reindex a post-analysis input copy: that copy may have
been changed by the workflow. A cache refresh therefore happens locally when
the remote helper cannot use a current fingerprint.

.. _remote-shallower-failure:

Failure and observability
-------------------------

Result-import recovery is automatic on compatible storage, with no additional
feature flag. Before preparing an import, the scripts check filesystem locking,
atomic replacement and file/directory synchronization using disposable metadata.
Use coordinated scripts and importer releases that contain recovery support.
This does not add SSH reconnection or require SSHFS.

Order recovery protects importer-enabled full Zarr and TIFF results as well
as shallow results, in both inline and detached workflows. It does not enable
any of the switches above. Importer-side shallow transaction recovery requires
an explicitly requested shallow operation and ``BIOMERO_SHALLOW_ZARR=true``;
ordinary import orders do not enter shallow preparation.

Recovery saves one small record per newly
staged workflow-result import plan, reuses order IDs on retry, and restores
interrupted local shallow transactions. It does not scan or migrate old OMERO
images, Plates or Zarrs. An explicitly retried older result without a record
requires review if existing importer orders make resubmission ambiguous.

If the preflight explicitly reports an unsupported lock or durable-write
operation, a fresh attempt uses legacy operations and logs that recovery is
unavailable. This happens before submitting import orders. A busy lock,
permission failure, disk-full error, storage outage or failure after recovery
has begun does not trigger fallback. Existing recovery records and unfinished
prune journals must be resolved using storage supporting recovery.

Failed imports retain their files and cannot report success in either mode.
In the legacy fallback, automatic order reuse is unavailable; review previous
orders before retrying. See the
`importer recovery guide <https://nl-bioimaging.github.io/BIOMERO.importer/shallow-zarr/#interrupted-imports-and-recovery>`_.

Unsupported results use full transfer and local importer handling.
A failed shallowing job runs a recovery job: interrupted
stores roll back; completed shallow stores retain their verified receipts.
Retrieval pauses if submission state or rollback cannot be resolved safely.
Results and journals remain available for recovery. ``keep-full`` is the only
failure policy.

Inspect the shallower task in workflow provenance, its Slurm job IDs, the
``.biomero-shallower/<task-id>/canonical.json.<job-id>.log`` files in the
workflow data folder on the cluster, and the ``.biomero-shallow-report.json``
inside the stores the helper processed.
Image-pull status remains under ``<slurm_script_path>/image-pulls``. Helper task
events do not replace the main analysis progress.

After a detached restart BIOMERO adopts submitted jobs or completed reports.
For an unresolved submission intent, reconcile the unique
``biomero-shallower-<task-id>`` job in Slurm accounting and retry retrieval.
Do not remove prune journals; they can contain arrays needed for rollback.
The :doc:`BIOMERO file reference <../developer/biomero-files>` lists every
``.biomero*`` file, which component writes it, and what happens if it is
deleted.
Keep the original image installed until outstanding recovery is complete.

The helper uses the trusted BIOMERO Slurm account, image, event store, and
import-order writers. Canonical managed identifiers are resolved through the
importer's existing authoritative local group mappings. The canonical store is
not mounted into the helper. ZIP remains the archive format.
