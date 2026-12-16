Backup and Restore
==================

.. important::
   The backup and restore scripts and flows included here are examples for inspiration. They are not recommendations and should be reviewed, tested, and adapted to your environment and policies.

.. include:: ../../backup_and_restore/README.md
   :parser: myst_parser.sphinx_

PostgreSQL Version Upgrade
--------------------------

Move to a new PostgreSQL version with a dump and restore. Back up the
databases with the backup script, then restore the OMERO dump into the new
PostgreSQL version:

.. code-block:: bash

   ./backup_and_restore/backup/backup_db.sh
   ./backup_and_restore/restore/restore_db.sh --dbType omero --postgresVersion 16

Pass ``--dumpPath <file>`` to restore a specific dump instead of the newest
``omero.<timestamp>.pg_dump``. The same scripts can also bring an existing
OMERO database into NL-BIOMERO.

For OMERO's own guidance, see `OMERO server backup and restore
<https://omero.readthedocs.io/en/stable/sysadmins/server-backup-and-restore.html>`_.
