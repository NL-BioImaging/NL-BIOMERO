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
standalone OME-Zarr. Only opening the stored result folder directly from disk,
for example in napari, shows the labels without the source pixels. How it works
is in the :doc:`developer guide <../developer/biomero-shallow-zarr>`.

.. note::
   **Summary for system administrators:**

   * Requires :doc:`analyzer-importer-admin` and ``IMPORTER_ENABLED=true``.
   * The demo enables it; other deployments set ``BIOMERO_SHALLOW_ZARR=true``.
     Setting it to ``false`` stops shallowing new results; existing shallow
     results keep working.
   * Shallowing runs on the cluster by default, as a small CPU-only Slurm job;
     ``BIOMERO_REMOTE_SHALLOW_ZARR=false`` moves it to the importer.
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

Only derived workflow results are shallowed, never original acquisition data.
A result is shallowed when its workflow declares that it left the input pixels
unchanged, when you enable **Skip original-pixel comparison** for that workflow,
or when a comparison with the source matches; otherwise it stays full. Set
the switch per workflow in the :ref:`admin settings <shallow-zarr-admin>`;
the full decision is in the
:ref:`developer guide <shallow-output-handling>`. A workflow's input format
(Zarr v2 or v3) is set per workflow under
:ref:`Zarr and Plate Workflow Types <zarr-workflow-types>`.

Choosing local or remote shallowing
-----------------------------------

Remote shallowing runs on the cluster before the return archive is created, so
less data travels back and the importer does no shallowing work. It follows the
same principle as the Zarr-to-TIFF conversion that BIOMERO runs on Slurm before
BIAFLOWS workflows: move the work to the compute, not to the OMERO server. Here
it is post-processing instead of pre-processing. Local shallowing needs no extra Slurm job, but the
full result is transferred and the importer does the shallowing. In both modes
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
     - Within enabled shallow storage, selects remote (default) or local
       shallowing. It cannot enable shallow storage on its own.
   * - ``BIOMERO_DETACHED_WORKFLOWS``
     - Independent; see :doc:`detached-workflows`.
   * - ``BIOMERO_ZARR_VIEWER_ENABLED``
     - Independent; see :doc:`zarrviewer`.

Then run ``SLURM_Init_environment`` and check the result with
``SLURM_check_setup``. Slurm Init installs the helper image that matches the
installed shallower package; the image is not configured, and the cluster must
be able to reach its registry. Runtime shallowing never downloads images: if
the helper image is missing, remote shallowing is skipped with a warning to run
Slurm Init, and the importer shallows eligible results locally.

Set the helper's resources in the **Shallow Zarr** section of the
:ref:`admin settings <shallow-zarr-admin>` or under ``[SLURM]`` in the shared
``web/slurm-config.ini``: ``remote_shallower_workers`` (also its CPUs per
task), ``remote_shallower_partition``, ``remote_shallower_mem`` and
``remote_shallower_time``. Blank values inherit the general Slurm settings.
The helper requests no GPU. Do not set these as worker environment overrides
in Compose: those take precedence over the saved values.

.. _remote-shallower-failure:

Failure and troubleshooting
---------------------------

- **Unsupported or failed remote shallowing falls back to the importer:** the
  full result is transferred and the importer shallows eligible results
  locally. A failed helper job is rolled back; completed shallow results keep
  their records. If the
  helper image is invalid, result retrieval stops with a setup error that names
  the required image: run Slurm Init and retry.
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
- **Shallow results from a 1.8.0 prerelease** use an earlier record format.
  Stable releases do not need this, but if you ran a prerelease with shallow
  storage enabled, run ``BIOMERO Migrate Shallow Storage (Admin Only)``: first
  in dry mode, then apply it after reviewing the count. It backs up the files
  it changes and copies no image pixels.
