OMERO Server Container
======================

The OMERO server container serves as the master node for the entire platform, handling core OMERO functionality with minimal but important customizations.

Overview
--------

Based on the official ``openmicroscopy/omero-server`` image, this container acts as the central coordination point for:

* Core OMERO server functionality
* Script execution coordination  
* Database management
* Ice grid management for distributed processing

Key Customizations
------------------

Script Installation
~~~~~~~~~~~~~~~~~~~

The container automatically installs three sets of scripts during build:

**1. BIOMERO.scripts**
   - Source: `NL-BioImaging/biomero-scripts <https://github.com/NL-BioImaging/biomero-scripts>`_
   - Location: ``/opt/omero/server/OMERO.server/lib/scripts/biomero/``
   - Purpose: Slurm-based image analysis workflows

**2. OMERO.figure Script**
   - Source: `ome/omero-figure <https://raw.githubusercontent.com/ome/omero-figure/refs/heads/master/omero_figure/scripts/omero/figure_scripts/Figure_To_Pdf.py>`_
   - Location: ``/opt/omero/server/OMERO.server/lib/scripts/omero/figure_scripts/``
   - Purpose: PDF export functionality for figures

**3. Labels2ROIs Script**
   - Source: `Cellular-Imaging-Amsterdam-UMC/label2rois v1.0.1 <https://github.com/Cellular-Imaging-Amsterdam-UMC/label2rois/releases/tag/v1.0.1>`_
   - Location: ``/opt/omero/server/OMERO.server/lib/scripts/omero/util_scripts/``
   - Purpose: Convert BIOMERO label images to OMERO ROIs

Configuration
~~~~~~~~~~~~~

``/startup/55-restore-config.sh`` runs after the image's own configuration
step (which drops and rebuilds the configuration) and, only when the marker
``RESTORE_CONFIG`` exists next to the snapshot ``/OMERO/backup/omero.config``
(or ``$CONFIG_BACKUP_PATH``), loads the snapshot settings that nothing else
set, then removes the marker. The deprecated
``backup_and_restore/`` scripts write that snapshot; ``scripts/backup.sh``
keeps it in its recovery material instead. The order and the restore steps
are in :ref:`backup-omero-config`.

**LDAP Integration Ready**
   - Config: ``01-ldap-config.omero``
   - Purpose: Pre-configured LDAP settings for enterprise authentication
   - Customizable via environment variables. Placeholder for now.

Dockerfile Key Changes
----------------------

.. code-block:: dockerfile

   # Install required scripts for analysis workflows
   RUN cd /opt/omero/server/OMERO.server/lib/scripts/ && \
       git clone --depth 1 --branch ${BIOMERO_VERSION} \
       https://github.com/NL-BioImaging/biomero-scripts.git biomero

   # Configuration restoration on startup
   ADD server/55-restore-config.sh /startup/
   # LDAP configuration (commented out until configured)
   # ADD server/01-ldap-config.omero /opt/omero/server/config/

Development Guidelines
----------------------

Configuration Changes
~~~~~~~~~~~~~~~~~~~~~

**Programmatic Configuration**: Always make configuration changes through scripts or environment variables to maintain stateless deployments:

.. code-block:: bash

   # Example: Add new configuration via startup script
   echo "config set -- omero.my.setting 'value'" >> /opt/omero/server/config/02-my-config.omero

**Environment Variables**: Use docker-compose environment variables for dynamic configuration:

.. code-block:: yaml

   environment:
     CONFIG_omero_db_host: "${POSTGRES_HOST}"
     CONFIG_omero_db_name: "${POSTGRES_DB}"

Zarr reader jars and the Glencoe repository
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``zarr-deps`` build stage resolves ``omero-zarr-pixel-buffer`` and its runtime
dependencies with Maven (``server/zarr-pixel-buffer/pom.xml``). Version 0.7.2 is only
published on the Glencoe Software repository. If Maven fails (for example because that host
is down), the build prints a warning with Maven's output and copies the jars listed in
``server/zarr-pixel-buffer/fallback-0.7.2.sha256`` from the pinned
``cellularimagingcf/omeroserver:1.9.0-beta.8`` image, verifying each checksum. Any Maven failure triggers it, not only a network error. The
build output is hidden when the step succeeds unless you use ``--progress=plain``, so check
``/opt/omero/server/zarr-deps-source`` in the image: it says ``maven`` or names the fallback image.
For 0.7.2 the reader jar is checked against its known sha256 on both paths. The fallbackonly works for 0.7.2; when you bump ``OMERO_ZARR_PIXEL_BUFFER_VERSION``, a Maven failure fails
the build, and you should update or remove the fallback (checksum list, image digest and the
version checks in ``server/Dockerfile``). Regenerate the list with ``sha256sum`` over the jars the
replacement image adds to ``lib/server``.

Adding New Scripts
~~~~~~~~~~~~~~~~~~

To add additional OMERO scripts:

1. **Via Git Repository** (recommended for script collections):

.. code-block:: dockerfile

   RUN cd /opt/omero/server/OMERO.server/lib/scripts/ && \
       git clone https://github.com/your-org/your-scripts.git

2. **Via Direct Download** (for individual scripts):

.. code-block:: dockerfile

   RUN curl -o /opt/omero/server/OMERO.server/lib/scripts/path/script.py \
       https://raw.githubusercontent.com/your-org/repo/main/script.py

Script IDs and Upgrades
~~~~~~~~~~~~~~~~~~~~~~~

OMERO.server registers the scripts under ``lib/scripts`` itself; the image
clones biomero-scripts at ``BIOMERO_SCRIPTS_VERSION`` when it is built. When the
content of a script file changes, OMERO gives it a new id and keeps the old row
(with its repository unset), because past jobs link to it. So every
biomero-scripts upgrade adds new script ids, and the old rows stay in the
database.

Never store or hard-code a script id. Find scripts by name through
``getScripts()``, which returns only the current row. Recreating the container
from the same image keeps the ids.

Testing Changes
~~~~~~~~~~~~~~~

1. **Build and test locally**:

.. code-block:: bash

   docker-compose -f docker-compose-dev.yml build omeroserver
   docker-compose -f docker-compose-dev.yml up -d omeroserver

2. **Verify script installation**:

.. code-block:: bash

   docker-compose exec omeroserver omero script list

3. **Check configuration**:

.. code-block:: bash

   docker-compose exec omeroserver omero config get

Related Documentation
---------------------

* :doc:`../architecture` - Overall system architecture
* :doc:`omeroweb` - Web interface development
* :doc:`biomeroworker` - Worker node development
* `OMERO Developer Documentation <https://omero.readthedocs.io/en/stable/developers/>`_
