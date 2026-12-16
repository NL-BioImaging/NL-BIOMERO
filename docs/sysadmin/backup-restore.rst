Backup and Restore
==================

.. important::
   The backup and restore scripts and flows included here are examples for inspiration. They are not recommendations and should be reviewed, tested, and adapted to your environment and policies.

.. include:: ../../backup_and_restore/README.md
   :parser: myst_parser.sphinx_

PostgreSQL Version Upgrade
--------------------------

Migrate to a new PostgreSQL version using pg_dump/pg_restore. The backup_and_restore scripts in this repo automate most steps and can also help migrate an existing OMERO DB into NL-BIOMERO.

.. code-block:: bash

   # Dump from old Postgres (inside container or via exec)
   docker exec -t nl-biomero_database_1 \
     pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB" \
     -f /tmp/omero.pg_dump
   docker cp nl-biomero_database_1:/tmp/omero.pg_dump ./backup_and_restore/backups/

   # Restore into new Postgres (version upgrade)
   # See: backup_and_restore/restore/restore_db.sh (Bash) or restore_db.ps1 (PowerShell)
   ./backup_and_restore/restore/restore_db.sh --dbType omero --postgresVersion 16

For OMERO's own guidance, see `OMERO server backup and restore
<https://omero.readthedocs.io/en/stable/sysadmins/server-backup-and-restore.html>`_.
