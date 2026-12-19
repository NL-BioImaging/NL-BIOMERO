System Administration Guide
===========================

Deployment, configuration and operation of NL-BIOMERO. Start with the core
setup before enabling dependent features. The demo opts into the supplied
features; existing deployments should follow each feature's enablement guide.

* :doc:`development-setup` — local development/demo setup
* :doc:`deployment` — full NL-BIOMERO deployment
* :doc:`docker-compose-scenarios` — container orchestration options
* :doc:`linux-deployment` — Linux deployment
* :doc:`slurm-integration` — connect BIOMERO.analyzer to the HPC cluster
* :doc:`omero-biomero-admin` — configure the Analyzer and Importer interfaces
* :doc:`analyzer-importer-admin` — shared-storage result import; prerequisite for Zarr workflows and shallow storage
* :doc:`remote-shallower` — reduce duplicate result storage; select local or remote processing
* :doc:`detached-workflows` — continue analysis after the submitting session ends
* :doc:`resumable-uploader` — browser uploads into the importer
* :doc:`zarrviewer` — authenticated viewing of registered OME-Zarr data
* :ref:`monitor-status-dashboards` — native Monitor and Status pages, and how to keep Metabase
* :doc:`metabase-admin` — legacy Metabase backup of the dashboards
* :doc:`ui-customization` — adapt the interface
* :doc:`backup-restore` — data protection and recovery
* :doc:`metadata-refresh` — explicitly requested annotation maintenance

.. admonition:: Found a ``.biomero*`` file?

   The :doc:`BIOMERO file reference <../developer/biomero-files>` lists each
   file BIOMERO writes next to results: what it is, which component writes and
   reads it, and whether it is safe to delete or move.
