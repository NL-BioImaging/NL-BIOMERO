Analyzer → Importer Integration
================================

.. note::
   This page explains how the integration works. To enable and configure it,
   see :doc:`../../sysadmin/analyzer-importer-admin`.

Overview
--------

.. tip::
   🎥 **Visual explanation · 1:24:** :ref:`See the in-place import route used for both source data and analysis results <video-in-place-importing>`.

Before this integration, analysis results (segmentation masks, measurements, etc.) produced by SLURM
workflows were imported back into OMERO exclusively via the OMERO API.  This means the files landed on
**OMERO server storage** (the ``/OMERO`` volume), which grows without limit and bypasses the managed
remote-storage layer.

With the Analyzer → Importer integration the result files are instead:

1. Written to the **shared remote storage** that BIOMERO.importer already monitors.
2. Imported **in-place** by BIOMERO.importer — the same way manual data imports work — so they end up
   in the importer's storage, not on the OMERO server volume.
3. **Permanently archived** in a dedicated ``.analyzed/<workflow-uuid>/<timestamp>/`` folder, alongside
   the original zip, metadata CSV, and SLURM log file, for full traceability.

This makes analysis results a first-class citizen of the same storage and permission model as incoming
research data, and avoids a split between "imported data" and "analysis results".

.. figure:: ./flow_diagram_ADI_import.png
   :alt: Analyzer result import flow via BIOMERO.importer
   :align: center
   :width: 80%

   Analysis results are moved to remote (importer) storage and then imported in-place by
   BIOMERO.importer, using the same pipeline as manual imports.

How it works
------------

Script selection
~~~~~~~~~~~~~~~~

The BIOMERO worker selects the import script based on the ``IMPORTER_ENABLED`` environment variable:

* ``IMPORTER_ENABLED=true``  → runs ``SLURM_Import_Results.py`` (importer-enabled path)
* ``IMPORTER_ENABLED=false`` (default) → runs ``SLURM_Get_Results.py`` (classic OMERO API path)

Both scripts are bundled with BIOMERO.scripts and are present on the OMERO server container.  The
biomeroworker reads the env-var at runtime and passes the correct script name to the workflow
orchestrator.

Result folder and group path
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The worker writes each run's results to its own
``.analyzed/<workflow-uuid>/<timestamp>/`` folder under the base path of the
user's active OMERO group. The hidden ``.analyzed`` directory keeps archived
analysis results apart from raw incoming data, and the per-run folder makes
repeated imports from the same workflow safe. The folder layout, how the group
base path is resolved and the permissions the worker needs are in the
:ref:`administration guide <analyzed-result-folder>`.

Upload order and in-place import
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

After copying result files to permanent storage, ``SLURM_Import_Results.py``:

1. Creates an **upload order** in the BIOMERO.importer tracking database
   (``INGEST_TRACKING_DB_URL``), pointing to the image files in ``.analyzed/…``.
2. Polls the database until the order reaches ``STAGE_IMPORTED`` or ``STAGE_INGEST_FAILED``.
3. Adds workflow metadata (key-value map annotations) to the imported images in OMERO once the
   import is confirmed.

BIOMERO.importer picks up the order, imports the files in-place, and updates the stage in the
tracking database.  The biomeroworker sees the status change via polling and reports back to the
user.

When the results contain no image files, ``SLURM_Import_Results.py`` skips the image import
before it creates a destination or an order, and still processes the other requested outputs
(tables, files and attachments). The run fails only when the image destination was the only
requested output.

Progress tracking
~~~~~~~~~~~~~~~~~

When ``track_workflows=True`` in ``slurm-config.ini``, task status updates are visible in the
OMERO.biomero web interface:

* ``IMPORTING`` — worker has written files to remote storage and submitted the upload order.
* ``IMPORTED`` — all upload orders confirmed as successfully imported by BIOMERO.importer.
* ``IMPORT_FAILED`` — one or more upload orders failed; check biomero-importer logs.

Configuration
-------------

Enabling the integration, the shared storage mount, the worker's environment
variables and volume mounts, non-Docker deployments and troubleshooting are
described in :doc:`../../sysadmin/analyzer-importer-admin`.

Related documentation
---------------------

* :doc:`biomero-importer` — BIOMERO.importer container reference
* :doc:`biomeroworker` — BIOMERO worker container reference
* :doc:`database` — Shared PostgreSQL database
* `BIOMERO.scripts repository <https://github.com/NL-BioImaging/biomero-scripts>`_
