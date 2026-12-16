OMERO Web Container
===================

The OMERO web container provides the web interface with extensive customizations and plugin integrations, specifically designed for development workflows.

Overview
--------

Based on ``openmicroscopy/omero-web-standalone``, this container includes:

* Custom web interface modifications
* Multiple OMERO plugins pre-installed
* Development-friendly configuration
* Integration with external services (Metabase, BIOMERO)

Development Workflow
--------------------

Development Mode
~~~~~~~~~~~~~~~

The development docker-compose (``docker-compose-dev.yml``) handles the web container specially:

* **Container stays alive** without starting OMERO.web automatically
* **Manual control** over web service restarts for live development
* **Volume mounts** for real-time code changes

**Why this approach?**
   For active plugin development, especially with the OMERO.biomero plugin, you need frequent restarts and live code changes.

OMERO.biomero Plugin Development
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The primary development target is the `OMERO.biomero plugin <https://github.com/Cellular-Imaging-Amsterdam-UMC/OMERO.biomero/tree/main>`_:

1. **Clone the plugin** in an adjacent folder to NL-BIOMERO:

.. code-block:: bash

   cd /path/to/workspace/
   git clone https://github.com/Cellular-Imaging-Amsterdam-UMC/OMERO.biomero.git
   # Your structure should be:
   # workspace/
   # ├── NL-BIOMERO/
   # └── OMERO.biomero/

2. **Follow the plugin README** for development setup
3. **Use the development container** for testing

**OMERO.biomero Features:**
   * **React.js user interface** for modern web interactions
   * **Django API** for service integration
   * **Service orchestration** for BIOMERO workflows
   * **Version 2.0 developments** with enhanced UI/UX

Key Installed Plugins
---------------------

Core OMERO Plugins
~~~~~~~~~~~~~~~~~~

.. code-block:: dockerfile

   RUN /opt/omero/web/venv3/bin/pip install \
           omero-figure \           # Figure creation and export
           omero-iviewer \          # Advanced image viewer
           omero-fpbioimage \       # FPBioimage integration
           omero-mapr \             # Metadata annotation and search
           omero-parade \           # Plate analysis and review
           omero-webtagging-autotag \ # Automatic tagging
           omero-webtagging-tagsearch # Tag-based searching

Supporting Libraries
~~~~~~~~~~~~~~~~~~~

**OMERO.forms Plugin**
   - Purpose: Dynamic form creation for data collection
   - Special handling: Automated user creation via startup scripts
   - Scripts: ``44-create_forms_user.py`` and ``45-fix-forms-config.sh``
   - Benefit: No manual setup required for forms functionality

**BIOMERO.importer (formerly OMERO ADI)**
   - Source: `OMERO-Automated-Data-Import <https://github.com/Cellular-Imaging-Amsterdam-UMC/OMERO-Automated-Data-Import>`_
   - Purpose: Automated import order creation
   - Integration: Used by OMERO.biomero for import workflows

**BIOMERO Library**
   - Source: `biomero <https://github.com/NL-BioImaging/biomero>`_
   - Purpose: BIOMERO Django API integration (REST API for BIOMERO via python library)
   - Configuration: the shared ``slurm-config.ini``, mounted at ``/opt/omero/web/OMERO.web/var/slurm-config.ini`` and edited through the admin interface

Custom Interface Modifications
------------------------------

Current modifications include:

**Pretty Login Page**
   - Enhanced visual design for login interface
   - Script: ``get_images_for_login_page.py``
   - Assets: Custom CSS and images

**Better Buttons**
   - Improved button clarity and UX
   - Modified default OMERO.web templates

**Script List Selectors**
   The web image preserves OMERO's script-dialog template and extends it with
   Chosen-aware list controls. Adding or removing a selector updates both the
   native form element and its searchable widget, so visible selections match
   the UUIDs submitted to the script.

**Database Pages Integration** *(Deprecated)*
    - *Replaced by OMERO.biomero plugin*
    - *Legacy features:*
      - Metabase dashboard embedding
      - Custom navigation elements

.. _uploader-data-flow:

Resumable Uploader Data Flow
----------------------------

.. tip::
   🎥 **Visual explanation · 1:24:** :ref:`See how uploads enter the same
   asynchronous in-place import route <video-in-place-importing>`.

The life cycle of a browser upload (see :doc:`../../sysadmin/resumable-uploader`
for its configuration) and its automatic import follows these steps:

1. **Initialize Uppy Client**

   - The user opens the "Upload images" tab in the OMERO.biomero plugin webclient.
   - The React frontend initializes the ``Uppy`` uploader with the ``Tus`` plugin, pointing to the ``/omero_biomero/upload/`` endpoint.
   - The chunk size is passed to the client (converted from ``UPLOADER.chunk_size`` setting).

2. **Upload Handshake (POST)**

   - The client initiates an upload by sending a ``POST`` request to ``/omero_biomero/upload/`` with ``Upload-Length`` and base64-encoded ``Upload-Metadata`` (such as filename, active group, and username).
   - ``TusUploadView`` verifies the user's OMERO session.
   - It generates a unique ``resource_id`` (UUID), initializes a temporary chunk file, and saves the metadata to ``<resource_id>.meta``.
   - Returns a ``201 Created`` status with the upload resource ``Location`` header pointing to ``/omero_biomero/upload/<resource_id>``.

3. **Streaming Chunks (PATCH)**

   - The client streams file chunks sequentially using ``PATCH`` requests to ``/omero_biomero/upload/<resource_id>`` with the current ``Upload-Offset``.
   - The server validates the offset, streams the bytes in 1MB buffer steps directly to the chunk file, and updates the metadata offset on disk.

4. **File Assembly & Relocation**

   - Once ``new_offset`` equals the total file length, the server triggers finalization.
   - The server resolves the destination directory based on the user group mapping setting.
   - The completed file is moved from the chunk directory to the target path. In case of duplicate filenames, a numeric suffix (e.g. ``_1``) is appended.
   - Temporary chunks and metadata files are deleted.

5. **Import Queue Trigger (POST)**

   - Upon successful completion, Uppy fires the ``upload-success`` event.
   - The frontend receives the finalized filename (exposed via the ``Upload-Filename`` header) and calls ``POST /omero_biomero/importer/import_uploaded_file/``.
   - The request contains the ``filename``, target ``datasetId``, ``datasetType`` (Dataset or Project), and target ``group``/``groupId``.

6. **Order Creation**

   - The backend checks user write access to the target dataset/project.
   - It searches candidate paths for the uploaded file.
   - Once validated, the backend queues a new order in the ingestion database (``imports`` table) via the ``log_ingestion_step`` utility with stage ``STAGE_NEW_ORDER`` ("Import Pending").

7. **Background Import Processing**

   - The ``biomero-importer`` daemon continuously polls the database for new orders in the ``STAGE_NEW_ORDER`` stage.
   - The worker validates the files, executes any associated preprocessing OCI containers (e.g., converting Incucyte datasets using Podman), and performs the final OMERO import to link the files in-place.

Dockerfile Key Sections
------------------------

**Plugin Installation**:

.. code-block:: dockerfile

   # Install OMERO.boost for BIOMERO integration
   RUN git clone -b main https://github.com/Cellular-Imaging-Amsterdam-UMC/omero-boost.git /opt/omero/web/omero-boost
   RUN /opt/omero/web/venv3/bin/pip install -e /opt/omero/web/omero-boost

**Automated OMERO.forms Setup**:

.. code-block:: dockerfile

   # Install OMERO.forms and setup automation
   RUN /opt/omero/web/venv3/bin/pip install omero-forms==2.1.0
   ADD web/44-create_forms_user.py /startup/
   ADD web/45-fix-forms-config.sh /startup/

**Interface Customizations**:

.. code-block:: dockerfile

   # Custom login page and styling
   RUN python3.9 /script/get_images_for_login_page.py /images/ /script/login.html ./webclient/templates/webclient/login.html
   ADD web/local_omeroweb_edits/pretty_login/login_page_images ./webclient/static/webclient/image/login_page_images/

Development Guidelines
----------------------

Starting Development
~~~~~~~~~~~~~~~~~~~~

1. **Use the development compose**:

.. code-block:: bash

   docker-compose -f docker-compose-dev.yml up -d

2. **The web container will be running but OMERO.web will not be started**

3. **For OMERO.biomero development**:

   - Clone the OMERO.biomero repository adjacent to NL-BIOMERO
   - Follow the plugin's README for development setup
   - Use the plugin's development tools to control OMERO.web

Making Changes
~~~~~~~~~~~~~

**For Plugin Development**:
   - Work in the respective plugin repository
   - Use volume mounts for live code changes; change to versioned pip installs on release.
   - Restart OMERO.web as needed for testing

**For Interface Modifications**:
   - Prefer plugin-based approaches over direct file modifications
   - Test changes in development mode before building production images
   - Consider migration path to plugin-based solutions

**For Configuration Changes**:
   - Modify ``01-default-webapps.omero`` for web app configurations
   - Use environment variables for dynamic settings
   - Test startup script changes in development containers

Customizing the Login Page
~~~~~~~~~~~~~~~~~~~~~~~~~~

Replacing the login banner or template with volume mounts, without rebuilding
the image, is described in :doc:`../../sysadmin/ui-customization`.

Testing
~~~~~~~

.. code-block:: bash

   # Build with changes
   docker-compose -f docker-compose-dev.yml build omeroweb
   
   # Test in development mode
   docker-compose -f docker-compose-dev.yml up -d
   
   # Check logs for issues
   docker-compose -f docker-compose-dev.yml logs omeroweb

Related Documentation
---------------------

* `OMERO.biomero Plugin <https://github.com/Cellular-Imaging-Amsterdam-UMC/OMERO.biomero/tree/main>`_ - Primary development target
* :doc:`omeroserver` - Server container development  
* :doc:`../architecture` - Overall system architecture
* `OMERO.web Developer Documentation <https://omero.readthedocs.io/en/stable/developers/Web/>`_
