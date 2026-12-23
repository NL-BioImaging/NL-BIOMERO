.. _cleanup-parse-output:

Clean Up Script Parse Output
============================

OMERO parses a script's parameters whenever a user opens its form or starts it.
Releases before the biomeroworker change described in
:doc:`../developer/containers/biomeroworker` left the parse's ``stdout`` and
``stderr`` files behind in the OMERO repository, unlinked to anything. They are
small, but every script start adds a pair. ``scripts/cleanup_parse_output.py``
deletes them through OMERO, so the database rows and the files go together.
New parses no longer leave them, so the clean-up is optional.

.. note::
   **Summary for system administrators:**

   * Back up first: :doc:`backup-restore`.
   * Run it inside the ``omeroserver`` container as an OMERO administrator.
   * It only reports unless you add ``--delete``; run the report first.
   * It only touches files named ``stdout`` or ``stderr`` that are older than
     7 days, sit in a script processor's temporary directory, and that nothing
     references.

Run it
------

.. code-block:: bash

   docker compose cp scripts/cleanup_parse_output.py omeroserver:/tmp/
   docker compose exec -e OMERO_PASSWORD=<root password> omeroserver \
       /opt/omero/server/venv3/bin/python /tmp/cleanup_parse_output.py          # report
   docker compose exec -e OMERO_PASSWORD=<root password> omeroserver \
       /opt/omero/server/venv3/bin/python /tmp/cleanup_parse_output.py --delete # delete

The report lists the count, bytes and ID range per file name. Running it twice
gives the same numbers. After ``--delete``, a second run reports nothing.

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Meaning
   * - ``--min-age-days``
     - Only files older than this (default 7).
   * - ``--batch-size``
     - Files per delete request (default 500); lower it to ease the load.
   * - ``--host``, ``--port``, ``--user``
     - OMERO connection (default ``localhost``, 4064, ``root``). The password
       comes from ``OMERO_PASSWORD`` or a prompt.

What counts as unreferenced
---------------------------

A file is deleted only when no other OMERO object points at it. The script
checks every foreign key to ``originalfile`` in the OMERO 5.6 database schema:

.. list-table::
   :header-rows: 1
   :widths: 40 60

   * - Table and column
     - Model
   * - ``joboriginalfilelink.child``
     - ``JobOriginalFileLink`` (the output of a script run stays linked)
   * - ``annotation.file``
     - ``FileAnnotation``
   * - ``filesetentry.originalfile``
     - ``FilesetEntry``
   * - ``pixelsoriginalfilemap.parent``
     - ``PixelsOriginalFileMap``
   * - ``originalfileannotationlink.parent``
     - ``OriginalFileAnnotationLink``
   * - ``roi.source``
     - ``Roi``
   * - ``count_originalfile_annotationlinks_by_owner``, ``count_originalfile_pixelsfilemaps_by_owner``
     - OMERO's own link counters, which it removes with the file
