.. _backup-restore:

Backup and Restore
==================

``scripts/backup.sh`` backs up an NL-BIOMERO deployment while it runs: a dump
of every PostgreSQL database, the OMERO repository without its caches, and the
files you need to rebuild the stack. Each run writes one checksummed set, and a
systemd timer runs it every night.

.. note::
   **Summary for system administrators:**

   * One command writes a backup set: ``scripts/backup.sh run --config backup.conf``.
   * One command installs the nightly timer: ``scripts/backup.sh install --config backup.conf``.
   * ``scripts/backup.sh verify --config backup.conf`` checks the newest set and
     fails when it is missing, incomplete or too old; use it in monitoring.
   * The stack keeps running during the backup.
   * Data imported in place and Zarr data on user storage are **not** in the
     set: back up that storage yourself.
   * Sets stay on this host. Copy them off the host, encrypted, to survive
     the loss of the host.
   * The older scripts in ``backup_and_restore/`` still work but are
     deprecated; see :ref:`backup-deprecated-scripts`.

What is backed up
-----------------

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - In the set
     - Notes
   * - Every database listed in ``DATABASES``
     - OMERO and BIOMERO in the demo; also Metabase when it uses PostgreSQL.
   * - The OMERO repository (``/OMERO``)
     - Without ``BioFormatsCache`` and ``FullText``, which OMERO rebuilds.
   * - The recovery material in ``RECOVERY_FILES``
     - ``.env``, SSH keys for the cluster, ``slurm-config.ini``,
       ``biomero-config.json``, group mappings, importer config.
   * - OMERO's own configuration
     - ``omero config get --show-password`` from ``OMERO_SERVER``: also the
       settings made with ``omero config set``, which Compose and ``.env``
       do not hold. Stored in the recovery material as ``omero.config``.
       A setting made with ``omero config set`` lasts on the source only
       until the server restarts; see :ref:`backup-omero-config`.
   * - Metabase on H2
     - Only while Metabase is stopped; see :ref:`backup-metabase-h2`.

Not in the set:

* **Data imported in place and Zarr data on user storage** (the demo's
  ``L-Drive``). OMERO keeps links to these files, so a restore without them
  shows the images but cannot open their pixels. Protect that storage with its
  own backup or snapshots.
* Container images: they are rebuilt from the versions pinned in ``.env``.
* Logs, and the data of the optional logging stack.

Consistency
~~~~~~~~~~~

Each database dump is consistent in itself. The OMERO repository is copied
while OMERO runs, after the dumps, in the order OMERO's
`backup guide <https://omero.readthedocs.io/en/stable/sysadmins/server-backup-and-restore.html>`_
recommends. A file that changes during the copy makes the script copy the
repository again, up to three times. The manifest of every set states this
mode.

Setup
-----

Run the script as the account that runs the stack (root for a Docker
installation). Copy the example configuration, adjust it and write one set:

.. code-block:: bash

   cp scripts/backup.conf.example backup.conf
   scripts/backup.sh run --config backup.conf
   scripts/backup.sh verify --config backup.conf

Then install the nightly timer, or ``--remove`` it again:

.. code-block:: bash

   sudo scripts/backup.sh install --config backup.conf
   systemctl list-timers nl-biomero-backup.timer

This writes ``nl-biomero-backup.service`` and ``nl-biomero-backup.timer`` to
``/etc/systemd/system``. A run missed while the host was off starts at the next
boot, and the service waits for the backup and data mounts. For rootless
Podman, run ``scripts/backup.sh install --config backup.conf --user`` as the
account that owns the stack; it writes systemd user units instead.

.. _backup-windows:

Windows hosts
~~~~~~~~~~~~~

Run ``backup.sh`` in a WSL distribution with Docker Desktop's WSL integration
turned on for it. Docker Desktop keeps named volumes inside its own VM, where
the distribution cannot read them, so set ``OMERO_DATA`` to a host path the
repository is bind-mounted from. Keep ``BACKUP_DIR`` on the distribution's own
file system (such as ``/var/backups/nl-biomero``): Windows drives under
``/mnt`` ignore the 0700 and 0600 modes. Run and check a set from WSL:

.. code-block:: bash

   scripts/backup.sh run --config backup.conf
   scripts/backup.sh verify --config backup.conf

``install`` needs systemd in the distribution. Otherwise schedule the run
with Task Scheduler, from a Windows prompt, with your distribution and
paths:

.. code-block:: bat

   schtasks /Create /TN "NL-BIOMERO backup" /SC DAILY /ST 02:30 /TR "wsl.exe -d Ubuntu -u root -- /home/<user>/NL-BIOMERO/scripts/backup.sh run --config /home/<user>/NL-BIOMERO/backup.conf"

The task runs while you are logged on. Hosts without WSL can keep using the
deprecated PowerShell scripts (:ref:`backup-deprecated-scripts`).

Configuration
~~~~~~~~~~~~~

``backup.conf`` holds ``KEY=value`` lines. The script reads them without
running the file and stops on an unknown key. Relative paths are resolved
against the directory of the configuration file; lists are separated by
spaces.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Key
     - Meaning
   * - ``CONTAINER_ENGINE``
     - ``docker`` (default) or ``podman``.
   * - ``COMPOSE_DIR``
     - Set: the container names are Compose services of this project.
       Empty: they are container names.
   * - ``BACKUP_DIR``
     - Required. Directory for the sets, created with mode 0700.
   * - ``DATABASES``
     - Required. ``label:container:user:dbname`` per database. Each is dumped
       with ``pg_dump`` inside its own container, as that user.
   * - ``OMERO_DATA``
     - The OMERO repository: a volume name, such as ``nl-biomero_omero`` (the
       Compose project name, an underscore, ``omero``), or a host path.
       Empty: not backed up.
   * - ``OMERO_EXCLUDES``
     - Top-level repository folders left out. Default
       ``BioFormatsCache FullText``.
   * - ``METABASE_H2_DIR``, ``METABASE_CONTAINER``
     - The Metabase H2 directory and container (default ``metabase``); see
       :ref:`backup-metabase-h2`.
   * - ``OMERO_SERVER``
     - The OMERO server container (``omeroserver`` in the demo). Its
       configuration goes into ``recovery-material.tar.gz``; the run fails
       when it cannot be read. Empty: not backed up.
   * - ``RECOVERY_FILES``
     - Files and directories for ``recovery-material.tar.gz``. A missing entry
       fails the run.
   * - ``MAX_AGE_HOURS``
     - ``verify`` fails when the set is older. Default 26.
   * - ``ON_CALENDAR``
     - When the timer runs, as a systemd ``OnCalendar`` value. Default
       ``*-*-* 02:30:00``.

Names (labels, containers, users, databases) may contain letters, digits and
``_ . -``; paths letters, digits and ``_ . @ / + -``.

.. _backup-metabase-h2:

Metabase on H2
~~~~~~~~~~~~~~

The demo's Metabase keeps its own data in an H2 file, which is corrupt when
copied while Metabase writes to it. With ``METABASE_H2_DIR`` set, the script
archives that directory only when ``METABASE_CONTAINER`` exists and is
stopped (``docker compose stop``, not ``down``); otherwise the run fails. A
deployment without Metabase (the default; see :ref:`monitor-status-dashboards`)
leaves ``METABASE_H2_DIR`` empty, and the step is skipped. Leave it empty for
the nightly backup too, and back up Metabase with a separate configuration while it is
stopped:

.. code-block:: bash

   docker compose stop metabase
   scripts/backup.sh run --config backup-with-metabase.conf
   docker compose start metabase

.. _backup-set:

The backup set
--------------

Each run writes ``<BACKUP_DIR>/<UTC time>/``, for example
``20261216T023000Z/``:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - File
     - Content
   * - ``<label>.pg_dump``
     - Custom-format dump of one database (``pg_dump -Fc``).
   * - ``omero-files.tar.gz``
     - The OMERO repository without the excluded caches.
   * - ``metabase-h2.tar.gz``
     - The Metabase H2 directory, when configured.
   * - ``recovery-material.tar.gz``
     - The ``RECOVERY_FILES``, stored under their absolute path without the
       leading ``/``, and ``omero.config``, OMERO's configuration with its
       passwords. Contains secrets: mode 0600.
   * - ``manifest.txt``
     - Time, checksum of the script, consistency mode, each component as
       included or skipped with the reason, the ``*_VERSION`` lines of ``.env``.
       No secret values.
   * - ``SHA256SUMS``
     - Checksums of the files above.
   * - ``COMPLETE``
     - Written last. Only a set with this marker is usable.
   * - ``FAILED``
     - Written instead when a step fails, naming the step. The set is kept for
       inspection; do not use it.
   * - ``omero-files.attempt-<n>.stderr``
     - Messages of a repository copy that was retried or failed.

The set holds every user's metadata and the stack's secrets: keep it readable
only by the account that runs the stack. Delete old sets yourself; the script
never deletes anything.

Checking a backup
-----------------

``verify`` only reads: it checks the markers, the checksums, that every
configured component is present, that ``pg_restore`` can list each dump (inside
the running database containers) and that each archive can be listed, and the
age. It exits with 1 on any failure.

.. code-block:: bash

   scripts/backup.sh verify --config backup.conf                 # newest set
   scripts/backup.sh verify --config backup.conf --set <set dir>

Restoring
---------

Restore by hand, onto fresh volumes, and check the result before you remove
anything you replaced. The commands are for the demo with Docker Compose on a
Linux host; replace ``docker`` with ``podman`` and the names with those in your
``backup.conf`` as needed. ``<set>`` is the set directory.

1. Check the set. ``verify`` lists the dumps inside the running database
   containers; on a host without a running stack, check the markers and the
   checksums instead:

   .. code-block:: bash

      scripts/backup.sh verify --config backup.conf --set <set>     # stack running
      cd <set> && test -e COMPLETE && test ! -e FAILED && sha256sum -c SHA256SUMS

2. Restore the recovery material into a scratch directory and copy the files
   you need back into place. On a new host, first check out NL-BIOMERO at the
   ``NL_BIOMERO_VERSION`` in ``<set>/manifest.txt``.

   .. code-block:: bash

      mkdir -m 700 /root/restore && tar -xzf <set>/recovery-material.tar.gz -C /root/restore

3. Stop the stack. On the same host, remove the volumes you restore, but only
   after step 1 passed (``docker compose down`` without ``-v`` keeps them):

   .. code-block:: bash

      docker compose down
      docker volume rm nl-biomero_database nl-biomero_database-biomero nl-biomero_omero

4. Create the stack's containers and volumes without starting OMERO, then start
   the databases:

   .. code-block:: bash

      docker compose up --no-start
      docker compose start database database-biomero

5. Load each dump into its database. The database image creates the empty
   database at first start; create any other database (such as ``metabase``)
   with ``createdb`` first.

   .. code-block:: bash

      docker compose exec -T database pg_restore -U omero -d omero --exit-on-error < <set>/omero.pg_dump
      docker compose exec -T database-biomero pg_restore -U biomero -d biomero --exit-on-error < <set>/biomero.pg_dump

6. Restore the OMERO repository into its volume (or the host path in
   ``OMERO_DATA``), keeping the file owners:

   .. code-block:: bash

      tar -xzpf <set>/omero-files.tar.gz --numeric-owner \
        -C "$(docker volume inspect --format '{{.Mountpoint}}' nl-biomero_omero)"

   A set taken while OMERO ran contains the source server's lock file
   ``.omero/repository/<uuid>/.lock``. The restored server prints ``WARNING:
   lock files in /OMERO`` at start and starts anyway. To avoid the warning,
   delete the stale lock before OMERO starts; the server writes a new one:

   .. code-block:: bash

      rm -f "$(docker volume inspect --format '{{.Mountpoint}}' nl-biomero_omero)"/.omero/repository/*/.lock

7. If the set has ``metabase-h2.tar.gz``, extract it into the Metabase
   directory with ``tar -xzf ... -C ./metabase``.

8. If the recovery material has ``omero.config``, let the server image's
   start-up hook restore it once (see :ref:`backup-omero-config`): put it
   where the hook looks, readable only by the OMERO user, and create the
   marker ``RESTORE_CONFIG`` next to it, before OMERO starts. Without the
   marker the hook does nothing:

   .. code-block:: bash

      repo="$(docker volume inspect --format '{{.Mountpoint}}' nl-biomero_omero)"
      owner="$(stat -c %u:%g "$repo")"
      install -d -m 700 -o "${owner%:*}" -g "${owner#*:}" "$repo/backup"
      install -m 600 -o "${owner%:*}" -g "${owner#*:}" /root/restore/omero.config "$repo/backup/omero.config"
      install -m 600 -o "${owner%:*}" -g "${owner#*:}" /dev/null "$repo/backup/RESTORE_CONFIG"

9. Start the stack with ``docker compose up -d``. If you did step 8, check
   that ``docker compose logs omeroserver`` shows ``Restored from
   /OMERO/backup/omero.config:`` with the setting names you expect, and then
   ``Removed /OMERO/backup/RESTORE_CONFIG``. The restored settings last until
   the next restart: to keep them, put them in a mounted ``.omero`` file or
   ``CONFIG_*`` variables, then delete ``$repo/backup/omero.config`` (it holds
   passwords and is copied into every backup of the repository).
   Log in, open an image, check the BIOMERO workflow history and the
   Import > Monitor and Analyze > Status pages. OMERO rebuilds the Bio-Formats cache on demand; rebuild the
   search index as described in OMERO's `search documentation
   <https://omero.readthedocs.io/en/stable/sysadmins/search.html>`_.
   Delete ``/root/restore`` when you no longer need it: it holds the
   stack's secrets.

To bring an existing OMERO server's data into NL-BIOMERO, follow steps 4 to 9
with its OMERO dump and ``/OMERO`` copy. Its ``omero config get`` output
needs care: the hook never replaces a value the deployment sets, so its
``omero.db.*``, ``omero.data.dir`` and certificate values are not taken over,
but every other setting in the file is. Copy only the settings you need into
a mounted ``.omero`` file instead of creating the marker.

.. _backup-omero-config:

OMERO configuration at start-up
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The OMERO server rebuilds its configuration at every start, so a setting
made with ``omero config set`` on a running server lasts until the next
restart. Lasting settings belong in a mounted ``.omero`` file or a
``CONFIG_*`` variable. The order, a later source winning:

1. The image's own settings.
2. Files mounted as ``/opt/omero/server/config/*.omero``.
3. The ``CONFIG_*`` environment variables of the Compose file and ``.env``.

After that, the image's ``55-restore-config.sh`` hook can add the settings of
the snapshot ``/OMERO/backup/omero.config`` that none of these set. It acts
only when the restore runbook (step 8) created the marker ``RESTORE_CONFIG``
in the same directory. It never replaces a value, so a snapshot cannot stop the
server from starting or undo a change in ``.env``, logs the names of the
settings it restored (never their values), and removes the marker, so the next
start is a normal start. Without the marker, a snapshot is not applied: the
log says so. That includes the snapshot the deprecated ``backup_server``
script rewrites at every backup.

PostgreSQL Version Upgrade
--------------------------

Move to a new PostgreSQL version with a dump and restore: write a set with
``scripts/backup.sh run``, change the ``postgres`` image tag of both database
services in ``docker-compose.yml``, and follow steps 1, 3, 4, 5 and 9 above.
In step 3 remove only the two database volumes; the OMERO repository stays.

Deployment with Ansible
-----------------------

A deployment that does not clone NL-BIOMERO can install the script at a
release tag and check its checksum:

.. code-block:: yaml

   - name: Install the NL-BIOMERO backup script at a pinned release
     ansible.builtin.get_url:
       url: "https://raw.githubusercontent.com/NL-BioImaging/NL-BIOMERO/{{ nl_biomero_version }}/scripts/backup.sh"
       dest: /usr/local/sbin/nl-biomero-backup
       checksum: "sha256:{{ nl_biomero_backup_sha256 }}"
       mode: "0750"
   - name: Write its configuration
     ansible.builtin.template:
       src: backup.conf.j2
       dest: /etc/nl-biomero/backup.conf
       mode: "0600"
   - name: Install and enable the nightly timer
     ansible.builtin.command: /usr/local/sbin/nl-biomero-backup install --config /etc/nl-biomero/backup.conf

.. _backup-deprecated-scripts:

Older backup scripts (deprecated)
---------------------------------

The Bash and PowerShell scripts in ``backup_and_restore/`` (``backup_master``
and the scripts it calls, the ``restore_*`` scripts) and
``deployment_scenarios/docker-compose-with-restored-data.yml`` stay for
existing deployments that call them and for Windows hosts without WSL. They
get no new features. Their known limits:

* No checksums or completeness marker: nothing tells a finished backup from
  an interrupted one.
* Metabase's H2 file is copied while Metabase runs, so the copy can be
  corrupt.
* The restore scripts are not tested.
* ``backup_server`` writes OMERO's configuration, passwords included, to
  ``/OMERO/backup/omero.config`` on the data volume, where it is copied into
  every backup of the repository.

To move to ``backup.sh``:

1. Write ``backup.conf`` (see `Setup`_), with ``OMERO_SERVER`` set and your
   container names; for Podman leave ``COMPOSE_DIR`` empty.
2. Run and verify one set, then install the timer and stop calling
   ``backup_master``.
3. The hook applies ``/OMERO/backup/omero.config`` only after a restore created
   the ``RESTORE_CONFIG`` marker next to it (the deprecated ``restore_server``
   scripts do). Before you delete that file, move the settings in it that
   Compose does not set into a mounted ``.omero`` file or ``CONFIG_*``
   variables; a restart otherwise loses them. Deployments that keep using the
   old scripts keep the file.
