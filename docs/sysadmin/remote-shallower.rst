Shallow OME-Zarr Storage
========================

Most workflow results repeat their input image pixels next to what the
workflow added, such as segmentation labels. Shallow storage stores those
repeated pixels only once: BIOMERO keeps the new labels and images of a result
and references the input image it already manages. In our acceptance
measurements this kept 84–90% less result data without making runs
significantly slower. Your original data is never changed.

Shallow results work as usual in OMERO: images open with their source pixels,
the :doc:`ZarrViewer <zarrviewer>` shows the labels, and a later workflow
automatically receives a complete OME-Zarr. When you need a result outside
BIOMERO, you can always
:ref:`reconstruct <reconstruct-shallow-zarr-on-disk>` it into a complete,
standalone OME-Zarr. Only the stored result folder itself is not a complete
OME-Zarr: a tool that opens it directly from disk, such as napari, cannot read
it as an image until it is reconstructed. How it works is in the
:doc:`developer guide <../developer/biomero-shallow-zarr>`.

.. note::
   **Summary for system administrators:**

   * Requires :doc:`analyzer-importer-admin` and ``IMPORTER_ENABLED=true``.
   * The demo enables it; other deployments set ``BIOMERO_SHALLOW_ZARR=true``.
     Setting it to ``false`` stops shallowing new results; existing shallow
     results keep working.
   * Shallowing runs on the cluster, as a small CPU-only Slurm job, when
     ``BIOMERO_REMOTE_SHALLOW_ZARR=true`` (the supplied Compose files default to
     it); otherwise the importer does it.
   * Run Slurm Init after installing or upgrading, so the helper image is
     installed on Slurm.
   * Back up the managed source data together with the results, as you
     already do: shallow results reference it.

.. list-table:: Benefits and trade-offs
   :header-rows: 1
   :widths: 50 50

   * - Benefit
     - Trade-off
   * - 84–90% less stored result data in our measurements.
     - Tools outside BIOMERO need a
       :ref:`reconstructed <reconstruct-shallow-zarr-on-disk>` copy instead
       of the stored result folder.
   * - No significant extra run time in our measurements.
     - Shallow results depend on their managed source, so keep both in the
       same retention and backup policy.
   * - Remote shallowing returns less data from the cluster and keeps the work
       off the OMERO server.
     - Remote shallowing adds one small CPU-only Slurm job per run.

Which results are shallowed
---------------------------

Only derived workflow results are shallowed, never original acquisition data;
anything BIOMERO cannot match to its input stays full. Per workflow you can
enable **Skip original-pixel comparison** in the
:ref:`admin settings <shallow-zarr-admin>`, which also give the decision order.
A workflow whose input format (Zarr v2 or v3, set under
:ref:`Zarr and Plate Workflow Types <zarr-workflow-types>`) differs from the
stored source keeps full results for that run.

Choosing local or remote shallowing
-----------------------------------

Remote shallowing runs on the cluster before the return archive is created, so
less data travels back and the importer does no shallowing work. Like the
Zarr-to-TIFF conversion that BIOMERO runs on Slurm for workflows that need
TIFF input, it moves the work to the cluster instead of the OMERO server; here
as post-processing instead of pre-processing. Local shallowing needs no extra
Slurm job, but the full result is transferred and the importer does the
shallowing. In both modes
a result can travel back in full when the cluster cannot compare it; the
importer then compares it locally.

In our acceptance measurements (remote shallow against full results, on Plates
of 18, 846 and 2,844 images with 9, 3 and 3 runs per configuration; no
local-shallowing runs), shallow storage kept 84–90% less result data and did
not make runs significantly slower: the extra Slurm job (2 CPUs, 1 GB memory,
no GPU in these runs; 0.34 and 3.22 allocated CPU-hours on the two larger
Plates) was largely offset by shorter result handling. The shallow runs used
**Skip original-pixel comparison**, so these timings exclude pixel-comparison
cost. See :ref:`shallow-results-measured` for the results.

Enable and configure
--------------------

Install compatible BIOMERO core, scripts, importer, shallower and schema
packages, then set these deployment environment values:

.. code-block:: ini

   IMPORTER_ENABLED=true
   BIOMERO_SHALLOW_ZARR=true
   BIOMERO_REMOTE_SHALLOW_ZARR=true

.. list-table:: Feature switches
   :header-rows: 1
   :widths: 35 65

   * - Switch
     - Effect
   * - ``IMPORTER_ENABLED``
     - Selects in-place result import; false uses classic result upload.
   * - ``BIOMERO_SHALLOW_ZARR``
     - Enables new shallow results. False keeps full results; existing shallow
       results can still be reconstructed from their sources.
   * - ``BIOMERO_REMOTE_SHALLOW_ZARR``
     - Within enabled shallow storage, true selects remote shallowing; false or
       unset selects local shallowing. It cannot enable shallow storage on its
       own. The INI equivalent is ``remote_shallow_zarr`` under ``[SLURM]``,
       which the admin settings' **Remote shallowing** switch saves.
   * - ``BIOMERO_DETACHED_WORKFLOWS``
     - Independent; see :doc:`detached-workflows`.
   * - ``BIOMERO_ZARR_VIEWER_ENABLED``
     - Independent; see :doc:`zarrviewer`.

Then run ``SLURM_Init_environment`` and check the result with
``SLURM_check_setup``. Slurm Init installs the helper image that matches the
installed shallower package; the image is not configured, and the cluster must
be able to reach its registry. Runtime shallowing never downloads images.

Set the helper's resources in the **Shallow Zarr** section of the
:ref:`admin settings <shallow-zarr-admin>` or under ``[SLURM]`` in the shared
``web/slurm-config.ini``: ``remote_shallower_workers`` (also its CPUs per
task), ``remote_shallower_partition``, ``remote_shallower_mem`` and
``remote_shallower_time``. A blank worker count means 1; blank partition,
memory and time inherit the general Slurm settings.
The helper requests no GPU. Do not set these as worker environment overrides
in Compose: those take precedence over the saved values.

.. _managing-canonical-storage:

Managing canonical storage
--------------------------

The first time a non-Zarr Image or Plate is used with shallow storage, BIOMERO
saves a full OME-Zarr copy of it, the **canonical copy**, in a ``.processed``
folder next to the source data. Shallow results reference its pixels. A copy
that results use is not duplicate data: shallow result plus canonical copy
cost about as much as one full result. A copy that nothing uses any more is a
cache: the next workflow on that object makes it again. Zarr data that is
already the right format (for example the importer's converted Zarr) is used in
place and never copied.

The admin script **BIOMERO Manage Canonical Storage (Admin Only)** shows the
disk use of canonical copies, much like ``docker system df``, and removes
copies that nothing uses, much like ``docker image prune``. Only full OMERO
administrators can run it. It writes a JSON report to
``/data/biomero-canonical-storage`` (or the **Report Directory** you give).
The report lists paths and object IDs of every group, so only the worker user
can read it; keep the reports of a prune with your backup notes.

.. list-table:: States of a canonical copy
   :header-rows: 1
   :widths: 20 55 25

   * - State
     - Meaning
     - Prune removes it
   * - in use
     - An unfinished workflow uses it as input.
     - No
   * - referenced
     - Shallow results use it; the source Image or Plate exists.
     - No
   * - stranded
     - Shallow results use it, but the source was deleted: it holds the only
       copy of those results' pixels.
     - No
   * - unused
     - Nothing uses it; the source exists, so a workflow can make it again.
     - Yes
   * - orphaned
     - Nothing uses it and the source was deleted.
     - Yes
   * - missing
     - OMERO still records it, but the folder is gone. The next workflow on
       the object makes a new copy when the storage is mounted on the worker;
       otherwise that workflow keeps full results.
     - Nothing to remove

**Report** (the default action) lists every copy with its state, size,
source, results and last use, with totals per state. **Prune** runs as a dry
run until you clear **Dry Run**, and lists exactly what it would remove.
Filters limit it to one group, to copies not used as workflow input for a
number of days, or to copies of a minimum size. A removed copy goes together
with its record on the source object, so the source looks as if it was never
copied. The report gives the reason it keeps each copy; what counts as a use is
described in the :doc:`shallow OME-Zarr details <../developer/biomero-shallow-zarr-details>`.

Prune refuses, and only reports, when:

* shallow results still use the old storage format: run
  **BIOMERO Migrate Shallow Storage (Admin Only)** first;
* workflow tracking is unavailable, or the inputs of an unfinished workflow
  cannot be read;
* a shallow result's references cannot be read.

When the storage cannot provide a file lock (some Windows or network mounts),
nothing on that storage is removed; on rootless Podman a copy the worker may
not delete is reported as "cannot remove". Prune preferably when no workflows
are starting.

Removing an unused copy does not change the OMERO viewer: source Images and
Plates are read from their original files. One effect is visible: a source
Plate that is not stored as
Zarr is offered in the :doc:`ZarrViewer <zarrviewer>` only while it has a
canonical copy, so after a prune that Plate is no longer offered there until
a workflow makes a new copy.

.. _remote-shallower-failure:

Failure and troubleshooting
---------------------------

- **Helper image missing:** remote shallowing is skipped with a warning to run
  Slurm Init; the full result is transferred and the importer shallows eligible
  results locally. An installed helper image that fails validation stops a new
  run before it starts, with an error to run Slurm Init.
- **Unsupported results or a rejected helper job** fall back the same way: the
  full result is transferred and the importer shallows eligible results
  locally.
- **Retrieval stops and keeps the output for recovery** when a failed helper job
  cannot be rolled back by its recovery job, when a resumed helper task finds
  its image missing or invalid, or when a submission cannot be resolved (see
  the next bullets). Fix the cause, run Slurm Init if the image is the problem,
  and retry retrieval.
- **Interrupted imports recover automatically** on storage that supports file
  locking and atomic replacement; BIOMERO checks this before each import. On
  storage that reports these as unsupported, it uses the older import path and
  logs that recovery is unavailable: review earlier import orders before
  retrying. See the
  `importer recovery guide <https://nl-bioimaging.github.io/BIOMERO.importer/shallow-zarr/#interrupted-imports-and-recovery>`_.
- **Where to look:** the shallower task in the workflow's provenance, its
  Slurm job IDs, the ``.biomero-shallower/<task-id>/*.log`` files in the
  workflow data folder on the cluster and the ``.biomero-shallow-report.json``
  in each processed result. The
  :doc:`BIOMERO file reference <../developer/biomero-files>` lists every
  ``.biomero*`` file and what happens if it is deleted.
- **After a detached restart,** BIOMERO adopts submitted helper jobs. If a
  submission is unresolved, find the ``biomero-shallower-<task-id>`` job in
  Slurm accounting and retry retrieval.
- **Do not remove** prune journals or the original image while a recovery is
  outstanding; rollback can need them.
