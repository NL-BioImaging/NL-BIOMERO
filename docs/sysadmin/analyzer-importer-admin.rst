BIOMERO.analyzer + BIOMERO.importer Integration
================================================

This guide covers connecting BIOMERO.analyzer's SLURM result import to BIOMERO.importer so that
analysis results land on your managed **remote storage** rather than on OMERO server storage.

.. versionadded:: 1.3.0

   Requires BIOMERO 2.3.0 or newer. The NL-BIOMERO demo enables this integration;
   existing deployments opt in with ``IMPORTER_ENABLED=true`` on the workflow
   worker and the shared-storage configuration below.

.. note::
   **Summary for system administrators:**

   * Enable with ``IMPORTER_ENABLED=true`` and provide a running importer service.
   * Share the result-storage paths, group mappings and tracking database
     configuration; the worker needs write access to the target group folders.
   * This is a prerequisite for BIOMERO Zarr workflows and
     :doc:`remote-shallower`. Configure it before those features.
   * With the flag disabled, analysis uses classic Get Results rather than this
     importer path. Disabling it does not migrate existing results.

For how the integration works, see :doc:`../developer/containers/analyzer-importer-integration`.

Overview
--------

Without this integration, results produced by analysis workflows (e.g., segmentation masks) are
transferred back to OMERO via the standard OMERO API and end up on the OMERO server volume.

With this integration enabled:

1. The biomeroworker copies results to the **shared remote storage** in a dedicated
   ``.analyzed/<workflow-uuid>/<timestamp>/`` folder.
2. It creates an **upload order** in the BIOMERO.importer tracking database.
3. BIOMERO.importer picks up the order and performs an **in-place import** — the same pipeline
   used for incoming research data.
4. The biomeroworker polls for completion and adds provenance metadata to the imported images.

This keeps analysis results under the same storage and permission model as raw data, avoids
bloat on OMERO server storage, and provides a consistent in-place import experience.

.. _required-config:

Required configuration changes
--------------------------------

``.env``
~~~~~~~~~

.. code-block:: ini

   IMPORTER_ENABLED=true

Use the component versions supplied with your selected NL-BIOMERO release.
For source builds, keep ``BIOMERO_IMPORTER_VERSION`` aligned with that release;
custom deployments need compatible worker and importer packages.

``docker-compose.yml`` — biomeroworker service
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add the following to the ``biomeroworker`` service:

**Build args** (so the Python library is installed in the container):

.. code-block:: yaml

   build:
     args:
       BIOMERO_IMPORTER_VERSION: ${BIOMERO_IMPORTER_VERSION}

**Environment variables**:

.. code-block:: yaml

   environment:
     IMPORTER_ENABLED: ${IMPORTER_ENABLED}
     INGEST_TRACKING_DB_URL: postgresql+psycopg2://${BIOMERO_POSTGRES_USER}:${BIOMERO_POSTGRES_PASSWORD}@database-biomero:5432/${BIOMERO_POSTGRES_DB}

.. note::
   ``INGEST_TRACKING_DB_URL`` must point to the **same** database used by the
   ``biomero-importer`` service so that upload orders are visible to the importer.

**Volume mounts**:

.. code-block:: yaml

   volumes:
     - "./config/biomero-importer:/opt/omero/server/config-importer:ro"
     - "./web/biomero-config.json:/opt/omero/server/biomero-config.json:ro"

* ``config/biomero-importer`` — directory containing ``settings.yml`` for BIOMERO.importer.
  The worker reads ``base_dir`` from this file to determine where to write result files.
* ``web/biomero-config.json`` — used by OMERO.biomero to define per-group folder mappings.
  The worker uses these to resolve the correct destination path for each OMERO group.

Storage and file-system setup
-------------------------------

Shared mount
~~~~~~~~~~~~~

The three containers below must all mount the same storage at the **same container path**:

.. list-table::
   :header-rows: 1
   :widths: 30 40 30

   * - Container
     - Purpose
     - Mount
   * - ``biomeroworker``
     - Writes ``.analyzed/`` directory tree
     - ``./web/L-Drive:/data``
   * - ``biomero-importer``
     - Reads files for in-place import and writes ``.processed/`` directory
     - ``./web/L-Drive:/data``
   * - ``omeroserver``
     - Resolves symlinks after in-place import
     - ``./web/L-Drive:/data``

.. note::

   The ``.processed`` subfolder name can be changed with the
   ``PROCESSED_DATA_FOLDER`` environment variable in the importer container;
   leaving it unset preserves the default. See
   :doc:`../developer/containers/biomero-importer` for details. This does not
   change the separate ``.analyzed`` results folder.

   For a custom folder with ``BIOMERO_SHALLOW_ZARR=true``, also set the same value
   on ``biomeroworker`` so generated canonical Zarrs use that folder. No worker
   setting is needed when shallow-Zarr is disabled.

.. _analyzed-result-folder:

Result folder structure
~~~~~~~~~~~~~~~~~~~~~~~

Results are placed under the OMERO group's subfolder on the shared drive:

.. code-block:: text

   <group_base_path>/
   └── .analyzed/
       └── <workflow-uuid>/
           └── <YYYYMMDD_HHMMSS>/
               ├── result_image.zarr/        # result images (or .tiff) and other outputs,
               ├── measurements.csv          #   as the workflow wrote them to data/out
               ├── metadata.csv              # workflow provenance, beside the images
               ├── <job_id>_out.zip          # results archive; removed after the import
               │                             #   unless it was attached to OMERO
               └── omero-<job_id>.log        # SLURM job log

Group path resolution
~~~~~~~~~~~~~~~~~~~~~

The ``<group_base_path>`` is resolved in order:

1. **Explicit mapping** in ``biomero-config.json``: if the user's OMERO group has a folder
   mapping configured in the OMERO.biomero UI, that folder is used.
2. **Fallback**: ``<base_dir>/<group_name>`` from ``settings.yml``.
   Example: group ``team-a`` with no mapping and ``base_dir=/data`` → ``/data/team-a/``.

The group is the **active OMERO group of the user who launched the analysis workflow**.

Permissions
~~~~~~~~~~~

The biomeroworker process (runs as the ``omero-server`` user and group, uid=1000 gid=994, by default) needs:

* **Write permission** on the group's base path.
* Permission to **create the group subfolder** if it does not exist yet (first workflow run for
  that group when no explicit mapping is configured).

Verify in the container:

.. code-block:: bash

   # Check ownership of the data root
   ls -la /path/to/L-Drive/
   touch /path/to/L-Drive/test_write && echo "Write OK" || echo "Write failed"

   # If needed, grant write access to UID 1000 and GID 994 or map containers to a different user with appropriate permissions.

Non-Docker deployments
-----------------------

If you are not using the NL-BIOMERO Docker Compose stack:

1. Install the ``biomero-importer`` Python library in the worker's virtual environment:

   .. code-block:: bash

       pip install biomero-importer==<version>

.. note::

    You can ignore Python requirement and Zarr version warnings. Those checks apply
    only to preprocessing or custom pipelines, which are not used in this setup.

2. Set environment variables before starting the OMERO processor:

   .. code-block:: bash

       export IMPORTER_ENABLED=true
       export INGEST_TRACKING_DB_URL=postgresql+psycopg2://user:pass@db:5432/biomero

3. Place configuration files at:

   * ``/opt/omero/server/config-importer/settings.yml``
   * ``/opt/omero/server/biomero-config.json``

4. Ensure the biomeroworker process has write access to the group folders in shared storage.
   See `BIOMERO.analyzer SLURM Integration <slurm-integration.html>`_ for the baseline worker
   deployment prerequisites.

Validating the setup
---------------------

After rebuilding and restarting the biomeroworker container, verify the library is available:

.. code-block:: bash

   docker-compose exec biomeroworker \
       /opt/omero/server/venv3/bin/python -c \
       "import biomero_importer; print('biomero-importer OK')"

Run a test analysis workflow. Afterwards check:

* A ``.analyzed/<uuid>/<timestamp>/`` directory appears on the shared drive.
* The upload order appears in the importer tracking database:

  .. code-block:: sql

     SELECT uuid, stage, created_at FROM imports ORDER BY created_at DESC LIMIT 5;

* Both the importer and the analyzer tabs from metabase show successful operations.
* You can find the imported images in OMERO.web using either UUID from the importer or analyzer.
* The imported images have Fileset Info in OMERO with info about `Imported with: --transfer=ln_s` `Imported from:`` and `Paths on server:`.

Zarr Workflow Support
---------------------

From BIOMERO v2.4.0 / NL-BIOMERO v1.4.0 onward, this integration is also a **prerequisite**
for Zarr-based analysis workflows (both regular Zarr workflows and Zarr plate workflows).
BIOMERO uses the same shared remote storage pathway to stage Zarr input data for SLURM jobs
and to retrieve results.

Without ``IMPORTER_ENABLED=true``, the Zarr workflow type toggles in the Analyzer Admin UI
have no effect and workflows will fall back to standard TIFF-based processing.

For per-workflow configuration of Zarr types, see :ref:`zarr-workflow-types`
in :doc:`omero-biomero-admin`.

Shallow OME-Zarr Storage
~~~~~~~~~~~~~~~~~~~~~~~~

With this integration configured, shallow storage can avoid duplicate pixels
in eligible workflow results. The demo enables it; other deployments opt in
with ``BIOMERO_SHALLOW_ZARR=true``. See :doc:`remote-shallower` for setup,
local/remote processing choices and storage/time trade-offs, and
:doc:`../developer/biomero-shallow-zarr` for how the data is represented and
reconstructed.

Troubleshooting
---------------

``biomero-importer`` not found
  Rebuild the biomeroworker image — the library is installed at build time.
  Confirm the ``BIOMERO_IMPORTER_VERSION`` build arg is present in the Compose file.

Upload order created but import never runs
  Confirm the ``INGEST_TRACKING_DB_URL`` on both biomeroworker and biomero-importer services
  point to the **same** PostgreSQL database.

Results still appear on OMERO server storage
  Confirm ``IMPORTER_ENABLED=true`` is set on the **biomeroworker** (not just omeroweb or
  biomero-importer).

``PermissionError`` writing to ``.analyzed``
  The ``omero-server`` user (UID 1000) lacks write access.  See `Permissions`_ above.

OMERO images not created after import succeeds
  The shared storage must be mounted at the **same path** in all three containers.  Check that
  the paths in docker-compose are consistent.

Import polling times out
  The worker waits up to 24 hours for each import order. If an import takes
  longer, check the importer logs; the limit is fixed in ``SLURM_Import_Results.py``.

.. _importer-stop-grace-period:

Stopping the importer
---------------------

On stop, BIOMERO.importer finishes running imports and exits cleanly
("Shutdown complete"). This needs an importer release that contains
BIOMERO.importer#88 (not in 1.5.1 or earlier). Docker kills the container once
``stop_grace_period`` runs out (10 s by default, 3 s on Docker Desktop), and the
restart fails the interrupted import ("Submit the order again").

* The compose files read ``BIOMERO_IMPORTER_STOP_GRACE_PERIOD`` (default ``5m``).
  Set it to about your longest normal import, for example ``15m`` for large
  screens; a stop waits that long for running imports.
* Rootless Podman with systemd: set ``TimeoutStopSec`` to at least the same value.

Related documentation
---------------------

* `BIOMERO.analyzer SLURM Integration <slurm-integration.html>`_ — baseline SLURM setup
* :doc:`../developer/containers/analyzer-importer-integration` — technical deep-dive
* :doc:`../developer/containers/biomero-importer` — BIOMERO.importer container reference
* :doc:`../developer/containers/biomeroworker` — biomeroworker container reference
* :doc:`omero-biomero-admin` — Zarr workflow type configuration in the Analyzer Admin UI
* :doc:`../developer/biomero-shallow-zarr` — how shallow results are stored
