BIOMERO Worker Container
========================

The ``biomeroworker`` image (``biomeroworker/Dockerfile``) is an
``openmicroscopy/omero-server`` node that runs only the **Processor-0** role of
OMERO.grid. Every OMERO script, including the BIOMERO scripts, therefore runs
here, next to the SSH access, Python packages and Slurm configuration that
BIOMERO needs.

.. code-block:: yaml

    # docker-compose.yml, omeroserver service
    CONFIG_omero_server_nodedescriptors: >-
      master:Blitz-0,Storm
      omeroworker-1:Tables-0,Indexer-0,PixelData-0,DropBox,MonitorServer,FileServer
      biomeroworker:Processor-0

Where IceStorm runs
-------------------

``Storm`` (OMERO.IceStorm) is on the ``master`` node, next to Blitz. The server
finds a processor by publishing ``willAccept`` on an IceStorm topic, so a
stopped Storm node means no script can start, even while ``Processor-0`` is
active. On ``master``, recreating ``omeroworker-1`` leaves scripts running, and
a restarted Blitz gives processors a new session, so they register again. A
site with its own ``nodedescriptors`` keeps its layout; move ``Storm`` to the
``master`` line to get this.

The split deployment in ``deployment_scenarios/docker-compose-biomero-client.yml``
runs the same image on another host as ``biomeroworker-external``, with
``99-run-external.sh`` as its start script.

What the image adds
-------------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Component
     - Notes
   * - ``biomero[full]``
     - BIOMERO core at ``BIOMERO_VERSION``, from PyPI. The ``full`` extra
       brings BIOMERO.importer, BIOMERO.shallower and the OMERO and Zarr
       libraries the scripts use (``omero-cli-zarr``, ``ezomero``,
       ``ome-zarr``, ``tifffile``, ``omero-metadata`` and others).
   * - BIOMERO scripts
     - The `biomero-scripts <https://github.com/NL-BioImaging/biomero-scripts>`_
       tag ``BIOMERO_SCRIPTS_VERSION``, cloned into
       ``lib/scripts/biomero``. The server image installs the same tag: OMERO
       lists the scripts from the server, and the detached supervisor imports
       the workflow pipeline here.
   * - ``bioformats2raw``
     - Bio-Formats to OME-Zarr converter on the worker's ``PATH``; the
       release is pinned in the Dockerfile.
   * - ``openssh-clients``, ``10-mount-ssh.sh``
     - SSH to the cluster. The start script copies the keys mounted at
       ``/tmp/.ssh`` (``SSH_HOST_PATH``) to ``/opt/omero/server/.ssh`` and sets
       their permissions, so no key is built into the image. Key and account
       setup: :doc:`../../sysadmin/slurm-integration`.
   * - ``processor.py``
     - The custom OMERO processor, described below.
   * - ``99-run.sh``
     - Replaces the base image's ``99-run.sh``: fills the worker address and
       master host into the ``worker.cfg`` and ``ice.config`` templates, then
       starts the node. The Dockerfile also removes ``60-database.sh``, which a
       worker does not need.

How a workflow's data travels
-----------------------------

.. tip::
   🎥 **Visual explanation · 0:58:** :ref:`See how OME-Zarr connects OMERO data to flexible workflow inputs <video-one-format-flexible-workflows>`.

.. mermaid::

   flowchart LR
       omero[(OMERO)] -->|reuse or export<br/>OME-Zarr| zarr[OME-Zarr input]
       zarr -->|SSH transfer| hpc[Slurm cluster]
       hpc -->|TIFF workflows only:<br/>convert on Slurm| wf[Workflow job]
       hpc -->|Zarr workflows| wf
       wf -->|results archive| imp[Result import]
       imp --> omero

How inputs are reused, reconstructed or exported is explained in
:doc:`../biomero-shallow-zarr`; how results are imported through
BIOMERO.importer in :doc:`analyzer-importer-integration`.

Custom processor
----------------

``biomeroworker/processor.py`` replaces OMERO's ``processor.py`` in the
worker's Python environment. It adds:

* **Environment forwarding:** OMERO scripts run as subprocesses that only
  receive the variables in ``ProcessI.make_env()``. The list adds the proxy
  variables, the database URLs, ``IMPORTER_ENABLED``, ``IMPORT_MOUNT_PATH``,
  the ``OMERO_BIOMERO_*`` configuration files and every variable in
  ``biomero.constants.slurm_env``. A script that reads a new variable needs it
  on the Compose service and in this list (or in ``slurm_env``); rebuild and
  recreate the worker afterwards.
* **Detached workflows:** with ``BIOMERO_DETACHED_WORKFLOWS`` enabled, the
  workflow scripts record a *launcher task* and return; a
  ``WorkflowSupervisor`` thread in this processor runs each queued workflow
  through the same ``execute_workflow_pipeline()`` that inline runs use. The
  switch is read through ``biomero.detached.detached_mode_enabled()`` and is
  also forwarded to ``omeroweb``, so OMERO.biomero shows the right session
  guidance. Settings: :doc:`../../sysadmin/detached-workflows`; launcher,
  claims and recovery: :doc:`../detached-workflow-supervisor`.

.. warning::
   This file overrides OMERO's own processor. When the OMERO base image is
   upgraded, compare it with the
   `upstream processor.py <https://github.com/ome/omero-py/commits/master/src/omero/processor.py>`_
   and merge relevant changes while keeping the additions above.

Configuration
-------------

Compose mounts the shared ``web/slurm-config.ini`` into the worker and points
``BIOMERO_SLURM_CONFIG_FILE`` at it; OMERO.biomero's admin form writes the same
file:

.. code-block:: yaml

    environment:
      BIOMERO_SLURM_CONFIG_FILE: ${BIOMERO_CONFIG_LOCATION}/slurm-config.ini
      SQLALCHEMY_URL: postgresql+psycopg2://...@database-biomero:5432/...
    volumes:
      - "${SLURM_CONFIG_HOST_PATH:-./web/slurm-config.ini}:${BIOMERO_CONFIG_LOCATION}/slurm-config.ini:ro"

What each setting does is in :doc:`../../sysadmin/omero-biomero-admin`; how
the shared file and the legacy layered configuration behave is in
:ref:`analyzer-configuration-management`. ``SQLALCHEMY_URL`` connects the
workflow tracking database and takes precedence over the INI value.

Restart of a failed processor
-----------------------------

``Processor-0`` is deployed with ``activation="always"``. If it exits with a
failure before its adapter is active (for example when it cannot register with
the OMERO server right after a worker restart), the IceGrid node disables it,
and by default nothing enables it again: scripts then fail with
``No processor available`` until an admin runs ``server enable Processor-0``.
The worker therefore sets ``IceGrid.Node.DisableOnFailure`` in ``worker.cfg``,
so the node enables and starts a failed server again after that many seconds,
for as long as it keeps failing. A processor that crashes while running is
restarted after the same delay.

``OMERO_WORKER_RESTART_DELAY_SECONDS`` (optional, default ``10``) sets the
delay. The start script accepts only a positive integer and otherwise stops
with a message. Sites that mount their own ``worker.cfg`` template or start
script need to add the ``IceGrid.Node.DisableOnFailure`` line themselves.
Tested by ``scripts/tests/test_worker_restart.py`` (a real ``icegridnode``
with a server that always fails to start).

Developing and inspecting
-------------------------

During development you can upload a changed script through OMERO.web and run
it without rebuilding. With detached workflows on (the demo default), the
supervisor runs the workflow pipeline from the scripts installed in this
image, so an uploaded ``SLURM_Run_Workflow`` only changes the launcher: rebuild
the worker, or turn detached mode off, to test pipeline changes. A release
installs the scripts from their tag. New
workflows are added in the admin interface (:ref:`adding-new-workflows`); see
:doc:`../workflow-development` for packaging them.

Check the cluster connection and configuration from the container:

.. code-block:: bash

    docker compose exec biomeroworker bash
    ssh localslurm   # the [SSH] host alias from slurm-config.ini
    python -c "from biomero import SlurmClient; print(SlurmClient.from_config().validate())"

Workflow tracking
~~~~~~~~~~~~~~~~~

.. tip::
   🎥 **Visual explanation · 1:26:** :ref:`See how immutable events provide live progress and later provenance <video-provenance-while-working>`.

BIOMERO records every workflow event in the tracking database. To inspect it:

.. code-block:: python

    from pprint import pprint
    from biomero import SlurmClient, WorkflowTracker

    slurmClient = SlurmClient.from_config()
    tracker = slurmClient.workflowTracker

    # Read notifications (events) from the log
    for n in tracker.notification_log.select(start=1, limit=10):
        pprint(n.__dict__)

    # Load one workflow aggregate by its UUID
    tracker.repository.get('00000000-0000-0000-0000-000000000000')

    # Replay events into the views from the start
    tracker.pull_and_process(leader_name=WorkflowTracker.__name__, start=1)

To rebuild the analytics views on an installation, run **Slurm Init** (see
the Analytics Settings in :doc:`../../sysadmin/omero-biomero-admin`).
``SlurmClient.initialize_analytics_system(True)`` drops all view tables and
rebuilds only the listeners enabled on that client, so do not call it with
listeners switched off on a live installation.

Troubleshooting
---------------

SSH, Slurm and configuration problems are covered in
:doc:`../../sysadmin/slurm-integration`. Specific to this container:

**Scripts do not run, or run on the wrong node**
   Check the ``nodedescriptors`` above and the grid with
   ``omero admin diagnostics``. Run one worker per tracking database
   (:doc:`../../sysadmin/detached-workflows`).

**Scripts fail with "No processor available" after a worker restart**
   ``server state Processor-0`` shows ``inactive (disabled)``. Current images
   retry by themselves (`Restart of a failed processor`_). On older images run
   ``omero admin ice server enable Processor-0`` and
   ``omero admin ice server start Processor-0`` on the OMERO server.

**Scripts fail with "No processor available! [0 response(s)]" but Processor-0 is active**
   Check ``omero admin ice server state OMERO.IceStorm`` (inside
   ``omeroserver``; under ``master``) and the ``No topic manager`` lines in
   ``Blitz-0.log``. A ``Storm`` on another node that is down causes both; move
   it to the ``master`` line.

**A script does not see an environment variable**
   See *Environment forwarding* under `Custom processor`_.

**Script and library versions do not match**
   The worker and the server must use the same ``BIOMERO_SCRIPTS_VERSION``,
   and it must match ``BIOMERO_VERSION``; rebuild both images after changing
   ``.env``.

Related Documentation
---------------------

* :doc:`omeroserver` - Server container
* :doc:`analyzer-importer-integration` - Analyzer + Importer integration
* :doc:`../../sysadmin/analyzer-importer-admin` - Analyzer + Importer setup
* `BIOMERO documentation <https://nl-bioimaging.github.io/biomero/>`_
* `OMERO.grid documentation <https://omero.readthedocs.io/en/stable/sysadmins/grid.html>`_
