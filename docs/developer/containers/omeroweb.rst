OMERO Web Container
===================

The ``omeroweb`` image (``web/Dockerfile``) is
``openmicroscopy/omero-web-standalone`` with the BIOMERO web apps, a few
OMERO.web template changes and startup scripts that configure them. To change
its look for your institution, see :doc:`../../sysadmin/ui-customization`.

What the image adds
-------------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Component
     - Notes
   * - `OMERO.biomero <https://github.com/NL-BioImaging/OMERO.biomero>`_
     - BIOMERO's Import and Analyze interface. Installed from PyPI at
       ``OMERO_BIOMERO_VERSION``; it brings BIOMERO core and BIOMERO.importer
       as dependencies. Reads the shared ``slurm-config.ini`` mounted at
       ``/opt/omero/web/OMERO.web/var/slurm-config.ini``.
   * - `OMERO.forms <https://github.com/NL-BioImaging/OMERO.forms>`_
     - Metadata forms, at ``OMERO_FORMS_VERSION``. ``44-create_forms_user.py``
       creates its user at startup and ``45-fix-forms-config.sh`` fills the
       environment values into ``01-default-webapps.omero``.
   * - `BIOMERO.ZarrViewer <https://github.com/NL-BioImaging/BIOMERO.ZarrViewer>`_
     - OME-Zarr viewer, at ``BIOMERO_ZARR_VIEWER_VERSION``;
       ``55-configure-zarr-viewer.py`` registers it when enabled
       (:doc:`../../sysadmin/zarrviewer`).
   * - OMERO apps
     - OMERO.figure, OMERO.iviewer, OMERO.fpbioimage, OMERO.mapr,
       OMERO.parade and the webtagging autotag/tagsearch apps, with
       ``whitenoise``. Versions are pinned in ``web/Dockerfile``;
       ``01-default-webapps.omero`` registers them, except the webtagging
       apps, which are installed but not enabled. Cross-origin access (CORS)
       is not enabled: a site that needs another origin, such as a React
       development server, can install ``django-cors-headers`` itself (OMERO.web already
       depends on it), enable its app and middleware, and set
       ``omero.web.cors_origin_whitelist`` to that exact origin, never
       allow-all.

Template changes
----------------

All files are in ``web/local_omeroweb_edits/`` and are copied over the
OMERO.web defaults:

* **Login page:** ``pretty_login/login.html``, ``ome.login.css`` and the
  images in ``pretty_login/login_page_images/``.
* **Script activity messages:** ``biomero-base-include.html`` keeps line breaks
  and monospace alignment in script messages.
* **Script dialog:** OMERO's ``script_ui.html`` is kept as
  ``omero_script_ui.html`` and extended with Chosen-aware list controls, so
  adding or removing a list selector updates both the form element and its
  searchable widget, and the visible selection matches the submitted UUIDs.
* **Top menu:** a clearer script button icon (``script-text-play.svg``).

Prefer a change in a plugin over another template override: overrides must be
checked against every OMERO.web upgrade.

Development
-----------

``docker-compose-dev.yml`` keeps the web container running without starting
OMERO.web, and mounts ``../OMERO.biomero`` and ``../OMERO.forms`` from the
folder next to NL-BIOMERO, so you start OMERO.web yourself and see code changes
without rebuilding. The steps are in :doc:`../getting-started` and the
`OMERO.biomero README <https://github.com/NL-BioImaging/OMERO.biomero#readme>`_.
The development container does not run the startup scripts, so test a change
to the image itself with the normal Compose file:

.. code-block:: bash

   docker compose build omeroweb
   docker compose up -d omeroweb
   docker compose logs omeroweb

.. _uploader-data-flow:

Resumable Uploader Data Flow
----------------------------

.. tip::
   🎥 **Visual explanation · 1:24:** :ref:`See how uploads enter the same
   asynchronous in-place import route <video-in-place-importing>`.

A browser upload (configured as described in
:doc:`../../sysadmin/resumable-uploader`) uses the TUS protocol through
OMERO.biomero, then enters the normal importer route:

.. mermaid::

   sequenceDiagram
       participant B as Browser (Uppy + Tus)
       participant W as OMERO.biomero
       participant D as Ingest database
       participant I as BIOMERO.importer
       B->>W: POST /omero_biomero/upload/ (Upload-Length, Upload-Metadata)
       W-->>B: 201 Created, Location /omero_biomero/upload/{resource_id}
       loop each chunk
           B->>W: PATCH /omero_biomero/upload/{resource_id} (Upload-Offset)
       end
       W->>W: assemble file, move to destination
       W-->>B: Upload-Filename
       B->>W: POST /omero_biomero/api/importer/import_uploaded_file/
       W->>D: new order (STAGE_NEW_ORDER, "Import Pending")
       I->>D: poll for new orders
       I->>I: preprocess if needed, import in place

1. **Handshake.** ``TusUploadView`` checks the OMERO session and resolves the
   destination. With **Upload to group folder** on and no folder mapped for the
   active group, it answers ``403`` with the reason, which the uploader shows.
   Otherwise it creates a ``resource_id`` (UUID) with a temporary chunk file and
   a ``<resource_id>.meta`` file holding the metadata (file name, active group,
   user name). The chunk size comes from ``UPLOADER.chunk_size``.
2. **Chunks.** The server checks each ``Upload-Offset`` and streams the bytes
   to the chunk file in 1 MB steps, updating the stored offset.
3. **Assembly.** When the offset reaches the file length, the file moves to the
   destination: the group folder's ``uploads/<username>/`` when **Upload to
   group folder** is on, the uploader destination when it is off. If the
   group's mapping was removed meanwhile, the upload is discarded with a
   ``403``. The file name is reduced to its bare name, and the destination must
   lie inside the upload folder or the group folder. A duplicate name gets a
   numeric suffix (``_1``). Chunk and metadata files are deleted.
4. **Order.** The frontend sends the file name, target ``datasetId``,
   ``datasetType`` (Dataset or Project) and ``group``/``groupId``. The backend
   checks write access to the target, finds the file in the allowed folder and
   queues the order with ``log_ingestion_step``.
5. **Import.** BIOMERO.importer picks up the order, runs any preprocessing
   container (for example an Incucyte conversion with Podman) and imports the
   files in place. The importer accepts only files inside its allowed import
   folders, which must include the same ``UPLOADER_DESTINATION_DIR`` as
   ``omeroweb`` (see :ref:`importer-allowed-folders`).

Related Documentation
---------------------

* :doc:`omeroserver` - Server container
* :doc:`../architecture` - Overall system architecture
* `OMERO.web developer documentation <https://omero.readthedocs.io/en/stable/developers/Web/>`_
