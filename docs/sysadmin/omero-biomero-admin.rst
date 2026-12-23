.. _omero-biomero-plugin-administration:

OMERO.biomero Plugin Administration
===================================

Use **Import → Admin** to manage browser uploads and group folders, and
**Analyze → Admin** to configure workflows and their Slurm resources. This page
follows the plugin's settings sections and explains what to change, when it
takes effect, and which deployment features it requires.

Administrators can switch to any group, but Import and Analyze only work in
groups they are a member of. To analyze in a group, add yourself to that group;
for oversight of other groups, use **Analyze → Status** with all users and all
groups.

Accessing Admin Interfaces
---------------------------

The admin interfaces are available through the OMERO.web plugin after logging in as an administrator:

1. Navigate to the OMERO.biomero plugin in OMERO.web
2. Select the "Admin" tab for Import or Analyze

Importer Admin Configuration
----------------------------

The Importer Admin tab manages settings for BIOMERO.importer (formerly ADI).

.. _importer-general-settings:

General Settings
~~~~~~~~~~~~~~~~

These controls save automatically to the ``UPLOADER`` section of
``biomero-config.json``. They do not use the Analyzer's **Save Settings** button.

.. list-table:: Browser upload controls
   :header-rows: 1
   :widths: 30 70

   * - Control
     - Effect
   * - **Enable Web Uploader**
     - Shows the **Upload images** tab. The demo enables this; the web service
       still needs the uploader's storage and reverse-proxy configuration.
   * - **Upload to group folder**
     - Assembles uploads under ``uploads/<username>`` in the active group's
       mapped folder. A group without a mapping cannot upload; its users see a
       warning instead of the upload area. The default uploader destination is
       used only while this is off.
   * - **Uploader Chunk Size (MB)**
     - Size of each resumable upload chunk, default 100 MB and minimum 1 MB.
       Keep it within the reverse proxy's request-body limit. This is a transfer
       chunk size, not a maximum image size.

See :doc:`resumable-uploader` for supported formats, destination permissions and
proxy setup. Conversion and preprocessing settings are managed separately from
these upload controls.

.. _group-folder-mappings:

Group Folder Mappings
~~~~~~~~~~~~~~~~~~~~~

**Purpose**: Restrict which OMERO groups have access to specific folders that the importer can import from.

**Configuration**:

- Each OMERO group can be mapped to one subfolder instead of the full mounted disk folder

**Setup Process**:

1. Select the target OMERO group
2. Open the folder picker and expand folders to reach the destination
3. Select the folder, confirm with **Select**, then click **Add mapping**

Use the edit or delete action in **Current Mappings** to change existing entries.
After editing, confirm the replacement with **Add mapping**. Deleting a mapping
saves immediately. The picker shows directories and filters out names
containing a dot, including hidden directories and stores such as ``.zarr``.
Folder mappings do not change filesystem permissions; the relevant services
still need access to the underlying storage.

Regular members can browse and import only from the folder mapped to their
group; administrators can use the whole mount. A link inside an import folder
that points outside the allowed folder is refused. The importer applies its own
list of allowed import folders as well; see
:ref:`importer-allowed-folders`.

.. _linked-storage:

Storage joined with links
^^^^^^^^^^^^^^^^^^^^^^^^^

Some sites join several storages into the one import mount with symbolic
links, for example a group folder ``/data/groupA`` that links to
``/mnt/storage1/groupA``, or a link inside a group folder that points to other
storage. Links pointing outside the allowed folders are refused unless their
target lies in a folder listed in the ``ALLOWED_IMPORT_ROOTS`` environment
variable. This applies to members and administrators alike, including a group
folder that is itself a link. Links to folders outside the allowed folders are
not shown in the folder browser, and a refused group folder shows a message
instead of its contents.

- Set ``ALLOWED_IMPORT_ROOTS`` in the host ``.env`` to the link targets: absolute
  folders separated by ``:``, for example
  ``ALLOWED_IMPORT_ROOTS=/mnt/storage1:/mnt/storage2``. The compose files pass
  it to ``omeroweb`` and ``biomero-importer``. It is an environment setting
  only; it is not part of ``biomero-config.json`` or the admin screens.
  Restart the services after changing ``ALLOWED_IMPORT_ROOTS``.
- Mount every listed folder at the same path in ``omeroweb``,
  ``biomero-importer`` and ``omeroserver``, and in ``biomeroworker`` when
  workflow results are imported from it.
- A listed folder is reachable only through a link inside a user's allowed
  folder, never by its own path: members still see only their group folder.
- Relative entries, ``/``, and the import mount or a folder containing it are
  ignored with a warning in the logs. A folder inside the import mount is
  accepted with a warning. Empty or unset keeps links confined to the allowed
  folders.
- Uploads are never written through these links. If a group folder, or its
  ``uploads`` folder, is a link to storage outside the import mount, uploads
  for that group are refused with a message while group-folder uploads are on.
  Use a real folder inside the import mount for uploads.

.. warning::
   Everything under a listed folder is importable by anyone who can create
   links in an import folder. List the narrowest folder that needs it.

Configuration File Management
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Uploader settings are saved to the JSON configuration file selected by
``OMERO_BIOMERO_CONFIG_FILE``. Its default is ``~/.biomero/biomero-config.json``.

Group mappings are saved to the dedicated JSON file selected by
``OMERO_BIOMERO_GROUP_MAPPINGS_FILE`` (default
``~/.biomero/group-mappings.json``). The plugin also updates mappings in an
existing legacy ``biomero-config.json``. When reading both files, entries in
the dedicated mappings file take precedence. Share that file with the worker
when using :doc:`analyzer-importer-admin`.

**Docker Mount Example**:

.. code-block:: yaml

   volumes:
     - "./web/biomero-config.json:/opt/omero/web/OMERO.web/var/biomero-config.json:rw"

**Important**: Give the container user write access to the configuration files
and their containing directories so updates can be saved.

**Additional Settings**: The configuration file contains more UI variables than what the Admin tab can modify directly.

Analyzer Admin Configuration
----------------------------

.. note::
   Zarr and Plate workflow controls require the :doc:`analyzer-importer-admin`
   integration (``IMPORTER_ENABLED=true``). Use the matched component versions
   supplied by your NL-BIOMERO release for Zarr v3 and shallow results. Enabling
   an input-format switch does not install the importer or update a workflow's
   supported formats.

The Analyzer Admin screen is split into two sections: BIOMERO.analyzer settings (left) and OMERO scripts (right).

Overview
~~~~~~~~

**Left Side**
   Workflow and cluster settings grouped into expandable sections

**Right Side**
   OMERO scripts, organized with admin scripts "Slurm Init" and "Slurm Check Setup" shown by default

For a new workflow, save its configuration, run **Slurm Init**, then use
**Slurm Check Setup** to verify installation. The icons beside settings distinguish
changes that need initialization from those used directly by new runs:

* **Runtime**: applies to new runs or requests after saving; already running
  jobs keep their launch settings.
* **Slurm Init**: save first, then run the script to create directories, install
  images, regenerate scripts or rebuild analytics as applicable.

Deployment feature flags are configured outside this form and may require
recreating the affected services. They are distinct from both indicators.

.. _analyzer-configuration-management:

Configuration Management
~~~~~~~~~~~~~~~~~~~~~~~~

The Analyzer form manages ``slurm-config.ini``. NL-BIOMERO shares this file
between OMERO.web and the workflow worker. With ``BIOMERO_SLURM_CONFIG_FILE``
set on both services, it is the authoritative file: additions, edits and
deletions in the form apply to that shared configuration.

Without that setting, BIOMERO retains its legacy layered configuration. Removing
a value in the form can reveal a value from another configuration file. The
note above **Save Settings** identifies which mode the deployment uses.

Supported environment overrides take precedence over INI values. A successful
save cannot override a worker's environment, and the web interface cannot show
worker-local overrides. Keep administrator-managed runtime settings in the
shared INI; use deployment configuration for feature flags and service secrets.

For container mounting and file sharing setup, see :doc:`slurm-integration`.

Settings Interface Usage
~~~~~~~~~~~~~~~~~~~~~~~~

**Edit Mode**
   Click the pencil icon to make fields editable

**Saving**
   Click **Save Settings** to write changes to disk. Resolve any validation
   errors first; their counts appear beside collapsed section titles.
   A save changes only the settings you edited: other lines, comments, order
   and formatting stay as they were, and a save without changes leaves the
   files untouched. The ``omeroweb`` log records one line per save with who
   saved and which options changed, without their values.

**Undo**
   Use "Undo All Changes" to reset current modifications

**Documentation**
   The **Administrator manual** link and book icons beside settings open the
   relevant guide in a new tab. Section help remains visible when collapsed.

**Cluster Scripts**
   Click **Slurm Init** or **Slurm Check Setup** in the settings guidance to open
   the same script dialog as the right-hand script cards. Save changed settings
   first, then review the script parameters and run it from that dialog.

.. _cluster-status-check:

Cluster Status Check
--------------------

The Run tab shows whether the Slurm cluster can be used. Its status is one of:

- **Checking** - no recent answer yet; the cards stay in their checking state
  and the page asks again every few seconds.
- **Online** - the cluster answered. The installed workflow versions come from
  the same check.
- **Offline** - the cluster could not be reached within the check timeout, or
  authentication failed (the message says which). Workflows cannot be started.
- **Unknown** - the check gave no usable answer (for example a failure that is
  neither unreachable nor authentication, or no answer after about 90 seconds).
  Use the refresh button to try again. Unknown never blocks a start.

A workflow card that shows **Description unavailable** could not load its
descriptor (for example because its repository URL is wrong); the card cannot be
opened and its tooltip gives the reason, while the other workflows work as usual.

The check is shared. One stored result serves every user, so ten people opening
the Run tab see the same answer and the cluster is checked by one check at a
time, normally once per interval. Opening the page never waits for the cluster:
when the stored result is too old, the page starts one background check. It
shows **Checking** when there is no stored result or the last one was offline;
an older online result is still shown as **Online** until the new one is stored.

The stored result is marked stale, so the next read starts a new check, when:

- an admin saves the Slurm or workflow settings;
- a start is refused because the cluster is unreachable;
- a workflow run, single or batched, loses its connection to the cluster;
- images are installed with **Slurm Init**.

Several triggers within one running check collapse into that single check. A
change BIOMERO cannot see, such as an HPC outage or a version installed by hand,
shows up at the next interval. So do the versions installed by **Slurm Init**,
which marks the check when it submits the images, not when they are done.

The server enforces the same rule as the cards: while the latest check says the
cluster is unreachable or authentication fails, starting a workflow is refused
(HTTP 503) for every user, so no one starts a run that is bound to fail. The
refused start also triggers a new check, so the recovery is noticed without
anyone opening the Run tab. Without a stored check, with an unreadable tracking database or without the
check script on the worker, starts are not blocked.

Two Runtime settings in ``[SLURM]``, also on the Slurm Settings page:

.. list-table::
   :header-rows: 1
   :widths: 28 14 58

   * - Setting (environment override)
     - Default
     - Meaning
   * - ``cluster_check_timeout`` (``BIOMERO_CLUSTER_CHECK_TIMEOUT``)
     - 10 s (1-300)
     - How long a check waits for the cluster before it reports offline. It
       does not retry and is independent of the SSH recovery window.
   * - ``cluster_check_interval`` (``BIOMERO_CLUSTER_CHECK_INTERVAL``)
     - 60 s (5-3600)
     - How old the stored check may be before a new one is made.

A nonempty environment variable takes precedence over the saved value; values
outside the range are clamped with a warning in the log.

The check runs as the script **SLURM Cluster Status**, started automatically by
the page. Members may see it in the Scripts menu. It needs no input and is
harmless to run by hand: the only effect is a fresh stored check. It leaves one
job row per run and no output files.

.. note::
   **Upgrading to 1.9:** the table ``biomero_cluster_snapshot`` that holds the
   stored check is created automatically and is a cache: it is safe to drop and
   the next check recreates it. No action is needed. Before 1.9, every status
   request left a stdout and a stderr file in OMERO; they are not removed
   automatically (cleanup is tracked in
   `OMERO.biomero#145 <https://github.com/NL-BioImaging/OMERO.biomero/issues/145>`_).
   Without the new script on the worker (or when the tracking database cannot be
   read), the Run tab falls back to the previous per-request check.

Settings Categories
-------------------

SSH Settings
~~~~~~~~~~~~

**SSH Alias Field**: Selects the SSH host alias used to connect to Slurm. It must
resolve in the SSH configuration available to the services that submit jobs.
Run **Slurm Init** after changing the cluster connection.

.. note::
   The alias must match an entry in your SSH config. For SSH setup and configuration details, see :doc:`slurm-integration`.

.. _ssh-recovery-window:

SSH recovery window
^^^^^^^^^^^^^^^^^^^

**SSH recovery window (seconds)** is a Runtime setting stored as
``[SLURM] ssh_recovery_timeout``. Temporary HPC connection failures are retried
for up to 900 seconds (15 minutes) by default, in both inline and detached
workflows. Missing or empty settings use this default. Enter a positive whole
number to change the window, or ``0`` for no retries: an operation that fails
because the connection is lost fails immediately. Saving applies to new
runs; Slurm Init is not required. A nonempty ``BIOMERO_SSH_RECOVERY_TIMEOUT``
environment override takes precedence over the saved value.

Each interruption gets its own window, starting at the first failed attempt.
Healthy job runtime does not consume it. Only replay-safe operations are retried;
authentication and permission failures still require administrator attention.
See :doc:`detached-workflows` for dependencies, recovery records and limitations.

SLURM Settings
~~~~~~~~~~~~~~

Paths
^^^^^

Use paths accessible to the Slurm account on the entrypoint and the relevant
compute nodes. Absolute paths are clearest; relative paths are resolved against
the remote account's home directory. Changing a path does not migrate existing
data or installed images.

.. list-table:: Storage and container paths
   :header-rows: 1
   :widths: 28 57 15

   * - Control
     - Purpose
     - Applies
   * - **Slurm Data Path**
     - Base directory for transferred inputs and workflow outputs on HPC.
     - Slurm Init
   * - **Slurm Images Path**
     - Workflow container images on HPC.
     - Slurm Init
   * - **Slurm Converters Path**
     - HPC format-conversion container images.
     - Slurm Init
   * - **Slurm Script Path**
     - Generated or custom Slurm job scripts.
     - Slurm Init
   * - **Slurm Data Bind Path**
     - Exposes storage inside workflow/conversion containers through
       ``APPTAINER_BINDPATH``. Leave blank when cluster defaults suffice.
     - Runtime
   * - **Apptainer Tmp Dir** / **Apptainer Cache Dir**
     - Locations for temporary image-build files and the container cache.
       Use when the normal locations lack space. Scheduled image pulls prefer
       node-local ``SLURM_TMPDIR`` when available.
     - Slurm Init

SACCT History Window
^^^^^^^^^^^^^^^^^^^^

Controls how far back Slurm job-history queries look. Set **SACCT Start Time**
to an absolute ``YYYY-MM-DD`` date, or **SACCT Days Ago** to a rolling window.
Days Ago takes precedence when both are set. With neither configured, the
built-in start date is ``2023-01-01``. Changes apply at runtime. This is separate
from the analytics rebuild window below.

Repositories
^^^^^^^^^^^^

Leave **Slurm Script Repository** empty to generate job scripts from workflow
descriptors using BIOMERO's template. Set it only when maintaining a compatible
repository of custom job scripts. Save and run **Slurm Init** after a change.

Processing Settings
^^^^^^^^^^^^^^^^^^^

Job Script Generation
"""""""""""""""""""""

Both switches change generated scripts and require **Slurm Init** after saving:

* **Env-File Submission** passes each job's parameters through a file. Use it
  when cluster SSH policies prevent reliable environment propagation to jobs.
* **Inject GPU Flag** makes GPU access conditional in generated scripts, so a
  workflow supporting both modes can use the same script on CPU and GPU.
  It does not make a GPU-only workflow capable of CPU execution or allocate
  GPUs by itself; resource requests come from the settings below.

Partition and GPU Fallback
""""""""""""""""""""""""""""""""

These are runtime defaults. Leave partition fields blank when the scheduler's
defaults are appropriate.

.. list-table:: Submission defaults
   :header-rows: 1
   :widths: 30 70

   * - Control
     - Effect
   * - **Default Partition**
     - Fallback for workflow and conversion jobs without a more specific
       partition. It takes precedence over a global ``sbatch_partition``.
   * - **Slurm Conversion Partition**
     - Partition for format-conversion jobs; takes precedence over Default Partition.
   * - **GPU Partition**
     - Partition used for GPU workflows unless the workflow sets its own partition.
   * - **GPU GRES** / **GPU GPUS**
     - GPU allocation using the cluster's ``--gres`` or ``--gpus`` convention.
       Choose one. Configuring both is invalid.

The workflow's **GPU Workflow** toggle activates GPU defaults. Per-workflow
SBATCH settings take precedence over matching defaults; check the effective
parameters shown on its card. A partition alone may not request a GPU. For
per-run CPU/GPU switching, the generated script must also use **Inject GPU Flag**.
Explicit GPU requests in Additional Slurm Parameters still apply independently
of the toggle.

.. _image-pull-settings:

Image Pull Settings
"""""""""""""""""""

**Pull Images via sbatch** moves container acquisition from the login node to
scheduled compute tasks. Slurm Init submits a bounded array for missing or
invalid images and reuses valid installed versions. When disabled, it uses the
legacy background shell path. These settings apply when running **Slurm Init**.

* **Pull CPUs**, **Pull Memory**, **Pull Time** and **Pull Partition** set resources
  for image acquisition, independently of analysis resources. Blank values
  inherit matching global SBATCH settings, then scheduler defaults.
* **Pull Concurrency** caps simultaneous image-acquisition tasks to control load
  on shared storage. It does not limit researchers' analysis jobs.

Use **Slurm Check Setup** to inspect readiness and per-image failures; each
image has a log ``pull-image-<array>_<task>.log``. Saving these settings or
refreshing GitHub version information does not install images.

ZIP Command
"""""""""""

**Slurm Zip Command** selects the HPC archive executable at runtime. Blank
auto-detects ``7z`` or ``7za``. Set ``zip`` to use Info-ZIP; the matching ``unzip``
executable must also be available. This controls archive handling, not
compression inside Zarr arrays.

.. _slurm-lock-command:

Slurm Lock Command
""""""""""""""""""

**Slurm Lock Command** is a Runtime setting stored as ``[SLURM] slurm_lock_cmd``.
BIOMERO runs it on the HPC in front of scripts that must not run twice at once:
job submission, input extraction and result archive creation. It is a template
in which ``{lock_file}`` and ``{busy_exit_code}`` are required and
``{wait_seconds}`` is optional; BIOMERO fills them in and appends the script.
The command must exit with ``{busy_exit_code}`` when the lock is not obtained in
time, so that BIOMERO asks again instead of failing. Blank uses the default::

   flock -w {wait_seconds} -E {busy_exit_code} {lock_file}

Change it only when the HPC has no ``flock``. BIOMERO core's ``setup_slurm()``
logs a warning when the lock command or ``sacct`` is missing on the cluster and
continues. The **Slurm Init** and **Slurm Check Setup** scripts do not run that
check and do not report these commands, so verify them on the cluster yourself
(``command -v flock sacct``). A nonempty ``BIOMERO_SLURM_LOCK_CMD`` environment override takes precedence over
the saved value.

Global Sbatch Parameters
""""""""""""""""""""""""""""""""

Add shared Slurm submission options as a full flag name and value, without
the leading ``--``. They are saved as ``[SLURM] sbatch_<flag>=<value>`` and apply
to new workflow, conversion and scheduled image-acquisition submissions.
Per-workflow overrides and dedicated conversion/image-pull settings take
precedence. Empty values are ignored.

Use the workflow's **Additional Slurm Parameters** for a single workflow.
See :ref:`workflow-sbatch-parameters` and the
`core Slurm configuration reference <https://nl-bioimaging.github.io/biomero/slurm-configuration.html>`_
for flag syntax and detailed precedence.

.. _shallow-zarr-admin:

Shallow Zarr
~~~~~~~~~~~~

Avoids storing another copy of original image pixels in eligible workflow
results. BIOMERO retains derived images and labels, and uses the known source
as the image background when an output declaration or workflow setting permits
it. Otherwise it compares compatible stored pyramid pixels. Unsupported or
ambiguous results stay full. Referenced sources must remain available.

This section appears when ``BIOMERO_SHALLOW_ZARR`` is enabled in the deployment;
it also requires the Analyzer–Importer integration. The demo enables shallow
storage. Other deployments opt in explicitly. The **Remote shallowing** switch
chooses where processing happens; turning it off selects local importer
processing rather than disabling shallow storage. The order in which BIOMERO
decides whether a result is shallowed is in the developer guide:
:ref:`shallow-output-handling`.

The **Skip original-pixel comparison** switch is on each workflow card under
**Shallow result storage**. Shallow storage saves space, but comparing returned
pixels with the input takes time. Enable the switch for a workflow you know
leaves original pixels unchanged, such as one that adds segmentation labels.
BIOMERO can then reuse the input without that comparison, reducing comparison
work per run. Original managed input pixels are never modified, and new labels
and other derived results are retained.

It is a **Runtime** setting: saving
applies to new runs. It stores the JSON workflow-name list
``[UI] original_pixels_not_required_workflows``. Missing, blank or ``[]`` means
no workflow shortcut. Turning it off does not disable automatic RO-Crate
handling; disable shallow storage to require full results. The setting is
independent of input format and is not inferred from Bilayers descriptors.

OMERO.biomero uses this saved preference as the default for a normal workflow
script input when launching a new run. An explicitly supplied input takes
precedence, including false. Running the OMERO script directly uses its own
default of false; scripts do not read the web interface's ``[UI]`` settings.

.. list-table:: Shallow result processing controls
   :header-rows: 1
   :widths: 28 57 15

   * - Control
     - Purpose
     - Applies
   * - **Remote shallowing**
     - Runs the helper on HPC before the return archive is transferred.
       Off processes the full transferred result in the importer.
     - Runtime
   * - **Shallower workers**
     - Positive worker count; also sets CPUs per task. The helper requests no GPU.
     - Runtime
   * - **Shallower partition**
     - Overrides Default Partition, then global ``sbatch_partition`` and finally
       the scheduler default.
     - Runtime
   * - **Shallower memory** / **Shallower time limit**
     - Helper limits. Blank values inherit matching global SBATCH settings,
       then scheduler defaults.
     - Runtime

The helper image is not a setting: Slurm Init installs the image of the
installed shallower package (see :doc:`remote-shallower`). The importer checks
receipts against its own installed shallower package and does not read this
form's INI file. See :doc:`remote-shallower` for enablement, compatible
components, storage obligations and measured costs and savings.

UI Settings
~~~~~~~~~~~

.. _plate-mask-preview:

**Plate Mask Preview**: Exposes a per-run option to create an extra OMERO Plate
showing one selected segmentation label in the original well/field layout.
This is useful for browsing masks directly in OMERO's Plate views. The primary
result Plate shows the image intensities; all labels remain available in the
OME-Zarr Viewer, even when this preview option is disabled.

The option is hidden by default. Enabling it allows users to request a preview;
it does not create one for every run. It requires Shallow Zarr and Plate results
imported into a Screen. If several labels are available, users select the label
by name. If no single label can be selected, only the preview is skipped.
Creating the preview adds OMERO objects and import work, while sharing the
existing label pixels. See :doc:`../developer/biomero-shallow-zarr` for details.

**Dangerous Jobs**: Allows users to create more than ten batch jobs. The
**Max Batch Jobs** setting caps that choice (10–1000; default 100). With Dangerous
Jobs disabled, the batching control stays within 2–10 jobs. This caps the user's
batch selection, not total cluster concurrency. Set a limit appropriate for your
cluster and OMERO capacity. These options apply after saving without Slurm Init.

**Descriptor lookup timeout**: How long the web waits for a workflow descriptor
from GitHub before it uses its cached copy (1–60 seconds; blank uses the
default of 5). It looks up descriptors only for the repositories of configured
workflows, plus, for administrators, a repository typed into this form before
it is saved. Without a cached copy, a lookup that times out shows an error;
raise the timeout if GitHub is slow from your network. Applies after saving
without Slurm Init.

Analytics Settings
~~~~~~~~~~~~~~~~~~

Records workflow events and builds the views used by monitoring, provenance and
dashboards. Keep **Track Workflows** enabled for the normal BIOMERO deployment.
Disabling it stops event recording and disables the listeners below, even when
their individual switches are on. Missing events cannot be reconstructed later.

.. list-table:: Tracking controls
   :header-rows: 1
   :widths: 30 70

   * - Control
     - Purpose
   * - **SQLAlchemy URL**
     - Analytics database connection. A deployment-provided ``SQLALCHEMY_URL``
       takes precedence; keep credentials in protected deployment configuration.
   * - **Enable Job Accounting**
     - Associates Slurm jobs with OMERO users for resource accounting.
   * - **Enable Job Progress**
     - Builds job-progress views used by the Status page.
   * - **Enable Workflow Analytics**
     - Builds workflow timing and performance views for the Status page.

These settings apply to new clients at runtime. Enabling a listener later can
replay recorded events; it cannot recover events from periods without tracking.

**Rebuild From Date** and **Rebuild From Days Ago** limit event replay when
**Slurm Init** rebuilds analytics views. Days Ago takes precedence when both
are set; leaving both blank gives a full rebuild. A limited rebuild excludes
older jobs from those views. It does not change the SACCT query window.
See :ref:`monitor-status-dashboards` for the dashboards these views feed.

A rebuild (**Rebuild Analytics Views** in **Slurm Init**, on by default) drops
these views and replays the recorded workflow events into them; the events
themselves are kept. On a long history this takes a long time, and the script's
result reports how long it took. Until it finishes, the dashboards and run
history show only part of the history, filling from the oldest runs. Untick it
when you only add workflows; Init then keeps the views as they are, and they
catch up at the next workflow event.

Run a rebuild when no workflows run, in a quiet window. If any workflow is
unfinished, **Slurm Init** still pulls images, updates scripts and validates,
but skips the rebuild and lists the unfinished workflows in its result. Tick
**Rebuild Views Even With Unfinished Workflows** to rebuild anyway; those
workflows then pause at their next status update until the views have caught
up.

A workflow whose process stopped without recording a result, or a view left by
an interrupted rebuild, can also show as unfinished. Check the listed workflows;
if none of them still runs, tick **Rebuild Views Even With Unfinished
Workflows**. This is also how to complete the views after an interrupted
rebuild: run **Slurm Init** again with both options ticked.

Converters Settings
~~~~~~~~~~~~~~~~~~~

**For Advanced Users Only**

These are HPC format converters used by analysis workflows. Importer
preprocessing (for example, converting Leica uploads to OME-Zarr) is configured
separately and is not changed here.

**Add Converter Button**: Click to add custom data converters

**Name Field**: Use ``X_to_Y`` format (e.g., ``zarr_to_tiff``)

**Docker Image Field**: Specify the container image URL

Use a versioned image that implements the required conversion interface. Save
and run **Slurm Init** to acquire it. The legacy Zarr-to-TIFF analysis route
receives v2 / OME-Zarr 0.4 input; native Zarr workflows skip that conversion.

.. warning::
   Custom converters require additional integration work. Most users should rely on built-in converters.

Workflows Settings
~~~~~~~~~~~~~~~~~~

**Purpose**: Add and manage analysis workflows available to users

.. _adding-new-workflows:

Adding New Workflows
^^^^^^^^^^^^^^^^^^^^

.. tip::
   🎥 **Visual explanation · 1:26:** :ref:`See how a pinned container and
   descriptor become a workflow users can run <video-adding-analysis-workflow>`.

1. **Click "Add Workflow"** to create a new workflow entry

2. **Configure Fields**:
   
   - **Model Name**: Unique lowercase workflow identifier; also used as its
     container folder under Slurm Images Path
   - **GitHub Repository**: Versioned URL to workflow code. BIOMERO caches
     its descriptor for 7 days for a version tag or commit and for 5 minutes
     for a branch (`how descriptors are cached
     <https://nl-bioimaging.github.io/biomero/slurm-configuration.html>`_).
   - **Slurm Job Script**: Job script path (usually auto-generated)
   - **Additional Slurm Parameters**: Custom SBATCH options for this workflow
   - **GPU Workflow**: Enables the shared GPU defaults for this workflow.
     Check the effective resource requests and any per-workflow overrides.
   - **Plate Workflow (Zarr Only)**: Accept an entire plate as one OME-Zarr
     store. Plate input requires Zarr and appears in the **Plate Workflows** tab.
   - **Also Allow Image Input**: Offer the same plate-capable workflow in the
     image tab as well. Requires plate support from the setting or descriptor.
   - **Zarr Format Required**: Pass OME-Zarr input directly to the workflow,
     skipping TIFF conversion. Also enabled by plate mode or a descriptor's Zarr
     requirement. Requires the :doc:`analyzer-importer-admin` integration.
   - **Zarr v3 input (OME-Zarr 0.5)**: Suboption below **Zarr Format Required**.
     Enable only for a workflow version that supports v3. Otherwise,
     input uses Zarr v2 / OME-Zarr 0.4. Hover a disabled switch for its prerequisite.

3. **Save Settings** to store the configuration

.. _workflow-descriptor-cache:

Workflow Descriptor Cache
^^^^^^^^^^^^^^^^^^^^^^^^^

The Run tab reads each workflow's descriptor from GitHub and keeps the answer
in a cache, so a page load or a restart does not ask GitHub again. OMERO.biomero
picks the cache in this order:

1. A cache you configured in ``omero.web.caches`` (for example Redis or a file
   cache), when it stores anything.
2. Otherwise a file cache in ``<OMERODIR>/var/biomero-descriptor-cache``. It is
   shared by the web workers and survives a restart of OMERO.web, so the first
   Run load after a restart makes no GitHub request. ``<OMERODIR>/var`` must be
   writable by the web user. A cache directory that other users can write to is
   refused, because its entries are read back as pickles.
3. Otherwise a per-worker memory cache, which is empty after every restart. This
   is the fallback when the file cache cannot be used; the web log says why.

Lifetimes are fixed and apply to any of these caches: a descriptor of a versioned repository URL (``/tree/vX.Y.Z``)
is kept for 24 hours, an unversioned URL for 1 hour. A second copy is kept for
30 days and is served when GitHub cannot be reached (for example on a rate
limit). Changing a workflow's version in the settings reads a new entry at once.
Deleting the directory is safe: the next load fills it again.

.. _workflow-sbatch-parameters:

Common SBATCH Parameters
^^^^^^^^^^^^^^^^^^^^^^^^

Enter one ``key=value`` pair at a time, without a leading ``--``, then press
Enter or add it using the control. Always use the extended flag name, such as
``cpus-per-task`` rather than ``c``. Values override the matching global defaults
for this workflow and apply to new runs after saving, without Slurm Init.

Choose memory, CPU, time, partition and GPU values supported by your cluster.
The book icon opens the official
`SBATCH options reference <https://slurm.schedmd.com/sbatch.html#SECTION_OPTIONS>`_.
Use either ``gres`` or ``gpus`` for GPU allocation, consistent with the shared
GPU settings. The card displays effective global settings and flags conflicts.

Editing Existing Workflows
^^^^^^^^^^^^^^^^^^^^^^^^^^^

**Edit Model**: Click the pencil icon next to a workflow to modify its settings

**Version Updates**: Change the GitHub Repository URL to update workflow versions

The **up to date** count compares configured versions with GitHub releases; it
does not indicate whether their containers are installed on HPC. **Refresh**
rechecks that information, subject to GitHub rate limits. Use **Slurm Check
Setup** for actual installation status.

The parameters in the run form and in the generated job script follow the
version in the configured URL. Users can still pick another installed version;
the container then follows their choice, and the form warns when that version's
parameters differ. To use those parameters, change the URL and run **Slurm
Init**.

**Parameter Management**: Add, edit, or delete Additional Slurm Parameters

**Reset Changes**: Use "Reset values" button to undo modifications to a specific workflow

**Remove Workflow**: Click "Delete model" to remove a workflow entirely

.. important::
   Always click "Save Settings" after making any modifications.

Required Follow-up Actions
^^^^^^^^^^^^^^^^^^^^^^^^^^

The icons beside settings show when changes apply. **Runtime** applies to new
runs or requests after saving. **Slurm Init** requires running that script after
saving. Hover an icon for its explanation. Sections containing both kinds show
both icons; individual fields or subgroups identify which applies.

After changing a workflow's repository, container folder or job script:

1. **Save Settings** first
2. **Run "Slurm Init" script** - installs changes on Slurm cluster
3. **Verify with "Slurm Check Setup"** - shows available/pending models

.. note::
   Workflow input modes, the Zarr version, GPU selection and Additional Slurm
   Parameters are runtime settings. They do not require Slurm Init.

.. _zarr-workflow-types:

Zarr and Plate Workflow Types
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

These controls require the :doc:`analyzer-importer-admin` integration
(``IMPORTER_ENABLED=true``). They determine the workflow's input format and the
image/plate tabs in which it is offered.

Zarr Input and Version
^^^^^^^^^^^^^^^^^^^^^^

With **Zarr Format Required**, BIOMERO reuses a compatible backing store or
prepares OME-Zarr input and skips TIFF conversion. The indented **Zarr v3 input
(OME-Zarr 0.5)** switch selects v3; off selects v2 / OME-Zarr 0.4. Native Zarr
workflows can select v3 with either Bilayers or BIAFLOWS descriptors. TIFF
conversion always uses v2.

The version switch is disabled until Zarr input is enabled manually or required
by a plate or descriptor, and while the workflow card is locked. Hover or focus
the disabled control for the reason.
Disabling Zarr clears its v3 selection when no plate or descriptor requirement
remains. Both the form and API reject saving v3 without Zarr or plate input.

The existing cube icon turns green for v3 instead of adding another icon. Its
tooltip names the Zarr and OME-Zarr versions. Plate workflows keep their plate
icon, with the same version color and tooltip. These indicators follow current
edits; **Save Settings** applies them to new runs.

Choosing a version does not convert existing stores. When an input is stored
in the other version, that run exports it from OMERO in the selected version
and keeps its result full. See :doc:`../developer/zarr-workflow-development`
for how input formats are matched. This setting does not change importer
preprocessing output formats.

Plate and Image Input
^^^^^^^^^^^^^^^^^^^^^

**Plate Workflow (Zarr Only)** preserves the well/field hierarchy in one
OME-Zarr input. Results are imported as plates, including available label views.
**Also Allow Image Input** additionally offers that same workflow in the image
tab, using the image dialog for those runs. Enable this only when the workflow
supports both input structures. Standard BIAFLOWS TIFF workflows do not support
plate input.

.. _biaflows-descriptor-note:

Descriptors and Saved Choices
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Bilayers descriptors already declare Zarr and plate requirements. Reading a
workflow repository can enable those controls, and descriptor requirements also
apply at runtime. Administrators can additionally enable supported input modes
manually. BIAFLOWS descriptors do not declare these file-type requirements.

Bilayers does not yet declare Zarr v2/v3 capabilities. The version is therefore
an explicit administrator choice: general Zarr support never automatically
selects v3. Rereading a descriptor preserves a valid manual version choice.

**Save Settings** persists JSON workflow-name lists in the existing INI ``[UI]``
section: ``plate_workflows``, ``dual_mode_workflows``, ``zarr_workflows`` and
``zarr_v3_workflows``. A missing or empty v3 list selects v2. Renaming or deleting
a workflow updates its saved list membership; **Reset values** restores its
loaded choices. The displayed spelling is Zarr or OME-Zarr; existing INI keys
and internal ``ZARR`` format values remain compatible.

Slurm Check Setup Output
~~~~~~~~~~~~~~~~~~~~~~~~

The "Slurm Check Setup" script provides:

- Exact **READY**, **RUNNING**, and **FAILED** image counts
- Concise per-image failure reasons
- **Available Models** with validated, non-empty versions
- **Available Converters**
- **Available Data**
- The location of per-image array logs and structured status

**Example Output**:

.. code-block:: text

   Image initialization:
     READY: 15
     RUNNING: 0
     FAILED: 1
     Failure details:
       imagej:v2 - manifest unknown (exit 22)

**Status Indicators**:

- ``READY`` - the existing or newly built SIF passed runtime inspection
- ``RUNNING`` - the array task is queued or building
- ``FAILED`` - the task ended with a concise permanent or exhausted-retry reason

.. _monitor-status-dashboards:

Monitor and Status dashboards
-----------------------------

**Import > Monitor** and **Analyze > Status** are native OMERO.biomero pages
that read the BIOMERO tracking database. They need no extra service. A member
sees their own imports and runs; an administrator can switch to all users and
open a bounded log excerpt for an import or a run. Metabase is an optional
legacy backup of these two tabs and is not updated.

Summary for system administrators
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 32 68

   * - Setting (OMERO.web environment)
     - Effect
   * - ``BIOMERO_STATUS_DASHBOARD``
     - ``native`` or unset: native pages (default; the demo sets ``native``).
       ``metabase``: the Metabase dashboards. Other values count as unset.
       With ``metabase`` and incomplete ``METABASE_*`` settings OMERO.web
       logs a warning and shows the native pages. Changing it needs a
       recreate of ``omeroweb``.
   * - ``BIOMERO_IMPORTER_LOGS_PATH``, ``BIOMERO_WORKER_LOGS_PATH``
     - Folders with the importer's logs and the worker's ``biomero.log*``,
       mounted read-only into ``omeroweb``. Where unset, the log section says
       logs are not available. The demo mounts both under
       ``/opt/biomero-logs`` from ``LOGS_HOST_PATH``.

Only administrators can read the log excerpts. The ``omeroweb`` user must be
able to read the mounted files; if it cannot, the page says logs are not
available and the OMERO.web log has a warning.

Keep Metabase
~~~~~~~~~~~~~

The Metabase service of the compose files sits behind the ``metabase`` profile
and starts only with it. A site that uses the Metabase dashboards, or
its own, keeps them with two lines in ``.env``, then recreates ``omeroweb``:

.. code-block:: bash

   BIOMERO_STATUS_DASHBOARD=metabase
   COMPOSE_PROFILES=IMPORTER_ENABLED,metabase   # keep your other profiles

``COMPOSE_PROFILES`` is a comma-separated list that your line **replaces**, so
write the profiles you already use plus ``metabase``. A site that runs the
importer (``COMPOSE_PROFILES=IMPORTER_ENABLED``) sets
``COMPOSE_PROFILES=IMPORTER_ENABLED,metabase``; setting only ``metabase`` would
drop the importer from the stack.

The ``METABASE_*`` values stay in ``.env`` as before. On the SSL scenario, also
uncomment the Metabase server block in ``nginx/nginx.conf``. See
:doc:`metabase-admin` for the legacy setup.

Interface Troubleshooting
-------------------------

**Saved Analyzer Setting Not Taking Effect**: Confirm the setting was saved,
check whether its icon requires Slurm Init, and check for worker environment
overrides or legacy layered configuration. Already running jobs retain their
launch settings.

**Importer Group Mapping Not Visible**: Re-select the active group; if its
folder list remains stale, log out and back in to reload it.

**Folder Missing from the Picker**: Expand its parent to load subfolders. Check
the mounted storage, service permissions and the picker's dot-name filter.

**Model Not Available After Adding**: Run the "Slurm Init" script after saving new workflow configurations

For SLURM connection, SSH, and deployment issues, see :doc:`slurm-integration`.

For the legacy Metabase backup (e.g., "Message seems corrupt" errors),
see :doc:`metabase-admin`.

Related Documentation
---------------------

* :doc:`slurm-integration` - SLURM cluster deployment, SSH setup, and system architecture
* :doc:`analyzer-importer-admin` - Analyzer + Importer integration (prerequisite for Zarr workflows)
* :doc:`remote-shallower` - Shallow storage deployment, helper setup and performance
* :doc:`resumable-uploader` - Browser upload storage, formats and reverse-proxy setup
* `BIOMERO configuration reference <https://nl-bioimaging.github.io/biomero/slurm-configuration.html>`_ - INI keys, environment overrides and submission precedence
* :doc:`metabase-admin` - Legacy Metabase backup: dashboards, embedding and troubleshooting
* :doc:`../developer/containers/omeroweb` - OMERO.web container setup
* :doc:`deployment` - Initial deployment configuration
* :doc:`docker-compose-scenarios` - Container orchestration examples
