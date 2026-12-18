# Spike: browser demo of NL-BIOMERO in GitHub Codespaces

Issue: [#155](https://github.com/NL-BioImaging/NL-BIOMERO/issues/155) (part of #151, FAIR items 6.2 and 6.3).
Date: 2 December 2026. Desk research and reading of the compose files only: no Codespace
was created, no stack started, no multi-GB image pulled. Everything marked **estimate** is
unmeasured and must be checked in one real Codespace before the design is committed to.

## Recommendation

**Conditional go, as a smaller variant.** It fits only an **8-core / 32 GB RAM / 64 GB disk** Codespace
(machine specs verified through GitHub's REST API, see below). The 2- and 4-core machines are out (disk and RAM).
The free allowance is about 14 hours per month on GitHub Free (120 core-hours) and 22 hours on Pro or for verified students (180),
after a first start of roughly 25 to 45 minutes (an **estimate**, as are the RAM figures; nothing was run), so it is a "try it" demo, not a classroom tool for many students.
Whether a prebuild can cache the image pulls is **unverified** (probably not).

The variant (implemented as the experimental `.devcontainer/` in this PR):

- OMERO.server, OMERO worker, BIOMERO processor, OMERO.web, two Postgres, Local-Slurm (database, slurmdbd, slurmctld, 2 nodes).
- Without BIOMERO.importer and Metabase, and with detached workflows and shallow Zarr off. Saves 3.75 GB compressed and about 2 GB RAM (estimate).
  Data goes in with `omero import` instead of the importer UI.
- Example data (six BBBC039 images). Today the Cellpose workflow image is pulled by Slurm Init on first use; pre-installing it needs the Local-Slurm demo image proposed below (planned, not built).

If the one-Codespace measurement shows the first start is above about 45 minutes or the stack swaps, the answer
becomes no-go for Codespaces and a recorded screencast plus the local quickstart is the fallback.

## 1. Resource needs

### Image sizes (Docker Hub API, linux/amd64, compressed; tags from `.env`, checked 2 Dec 2026)

| Image | Compressed | Uncompressed (local `docker images`; shared layers counted per image) |
| --- | --- | --- |
| `cellularimagingcf/omeroserver:1.8.0` | 2,149 MB | 3.64 GB |
| `cellularimagingcf/omeroworker:1.8.0` | 2,066 MB | 3.43 GB |
| `cellularimagingcf/biomero:1.8.0` (processor) | 3,123 MB | 4.8 GB |
| `cellularimagingcf/omeroweb:1.8.0` | 1,268 MB | 2.78 GB |
| `cellularimagingcf/biomero-importer:1.5.0` | 2,918 MB | 6.7 GB |
| `postgres:16` (used twice, one image) | 166 MB | 0.45 GB |
| `metabase/metabase` (compose pins a digest; current latest shown) | 834 MB | not measured |
| **NL-BIOMERO subtotal** | **12.5 GB** | about 22 GB |
| `slurm-docker-cluster-base` (slurmdbd, c1, c2) | 610 MB | 1.6 GB |
| `slurm-docker-cluster-slurmctld` | 630 MB | 1.66 GB |
| `mariadb:10.10` | 122 MB | 0.4 GB |
| **Local-Slurm subtotal** | **1.4 GB** | about 3.7 GB |
| **Stack total** | **13.9 GB (upper bound)** | about 26 GB (upper bound) |
| Smaller variant (no importer, no Metabase) | 10.1 GB | about 18 GB |
| Cellpose workflow `torecluik/w_nucleisegmentation-cellpose:v1.4.1` | 4,970 MB | a SIF of similar size, plus the Apptainer cache |

The compressed sizes are a plain sum and therefore an **upper bound**: Docker pulls shared layers once and the NL-BIOMERO images share their OMERO base layers, so the real pull is smaller (not measured). The uncompressed column is a single reading (n = 1) from `docker images --format '{{.Repository}}:{{.Tag}} {{.Size}}'` on one Windows Docker Desktop host, for locally built images of this repository (the 1.8.0 era; the `biomero` processor image ranged 4.8 to 6.1 GB across local builds). Docker Desktop counts shared layers once per image, so the sums are upper bounds. Docker Hub exposes only compressed sizes.

### RAM (estimate, not measured: no stack was started for this spike)

| Service | Steady RAM (estimate) |
| --- | --- |
| omeroserver (Blitz JVM) | 1.5 to 2.5 GB |
| omeroworker-1 (Tables, PixelData, Indexer, DropBox) | 1.5 to 2 GB |
| biomeroworker (Processor, Python, SQLAlchemy) | 0.5 to 1 GB |
| omeroweb (gunicorn) | 0.5 to 1 GB |
| 2 x Postgres | 0.3 GB |
| Metabase (JVM) | 1 GB |
| BIOMERO.importer | 0.5 to 1 GB, more while converting |
| Slurm: MariaDB, slurmdbd, slurmctld, c1, c2 | 0.5 GB idle |
| A Cellpose job on a node (`RealMemory=5120`, 4 CPUs per node in `slurm.conf`) | 3 to 5 GB |

Steady total about 7 to 10 GB for the small variant, 9 to 12 GB with importer and Metabase; with a running job 12 to 17 GB.
16 GB (4-core) is marginal and would swap during a job; 32 GB (8-core) is comfortable. The measurement to take: `docker stats` after login and during one Cellpose run.

### Disk

About 18 GB (small variant) to 26 GB (full) of images, plus the Cellpose image and its SIF (5 to 10 GB), the OMERO data volume and logs.
That exceeds 32 GB for the full stack and is tight for the small one; the 64 GB disk of the 8-core machine fits.

### Codespaces machine types and quota

Machine specs come from GitHub's REST API, `gh api repos/NL-BioImaging/NL-BIOMERO/codespaces/machines` (`GET /repos/{owner}/{repo}/codespaces/machines`; read-only, queried 2 December 2026; it creates nothing and costs no quota). The documentation pages do not list RAM or disk per type. The API returned the four types below for this repository; a 32-core type was not offered for it. Organisation owners can restrict machine types, so a visitor's own account or organisation may offer less. Setting `hostRequirements` in the devcontainer filters the picker to types that meet it ([docs](https://docs.github.com/en/codespaces/setting-up-your-project-for-codespaces/configuring-dev-containers/setting-a-minimum-specification-for-codespace-machines)).

| API name | Cores | RAM | Disk | Core-hour multiplier | Paid price per hour | Fits? |
| --- | --- | --- | --- | --- | --- | --- |
| `basicLinux32gb` | 2 | 8 GB | 32 GB | 2 | $0.18 | No |
| `standardLinux32gb` | 4 | 16 GB | 32 GB | 4 | $0.36 | No (disk, marginal RAM) |
| `premiumLinux` | 8 | 32 GB | 64 GB | 8 | $0.72 | **Yes, small variant** |
| `largePremiumLinux` | 16 | 64 GB | 128 GB | 16 | $1.44 | Yes, not needed |

Quota ([billing docs](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)): GitHub Free 120 core-hours and 15 GB-month storage per month; GitHub Pro 180 core-hours and 20 GB-month.
Verified students get the Pro amount on their personal account: "up to 180 core hours per month", equivalent to GitHub Pro ([GitHub Education for students](https://docs.github.com/en/education/about-github-education/github-education-for-students/about-github-education-for-students)).
Organisation and enterprise accounts have no free quota (billing page above), so the demo is for visitors' personal accounts.
Overage storage is $0.07 per GB-month.

| Account | Core-hours | Hours on 8-core | First start (estimate 0.5 to 0.75 h = 4 to 6 core-hours) |
| --- | --- | --- | --- |
| Free | 120 | 15 | 114 to 116 core-hours left, 14.25 to 14.5 h |
| Pro or verified student | 180 | 22.5 | 174 to 176 core-hours left, 21.75 to 22 h |

Storage is a second limit: a 64 GB Codespace kept, even stopped, uses 64 GB-month per month, so the 15 GB-month Free allowance lasts about 7 days (15 / 64 of a month). The demo must say "delete the Codespace when done".
The default idle timeout (30 minutes) stops the Codespace, so a Slurm job in flight can die unless the visitor keeps the tab active; the stack restarts from its volumes on resume.

### Prebuilds

A [prebuild](https://docs.github.com/en/codespaces/prebuilding-your-codespaces/about-github-codespaces-prebuilds) stores a snapshot per repository, branch, `devcontainer.json` and region.
It runs `onCreateCommand` and `updateContentCommand`; `postCreateCommand` does not run in the prebuild. The docs do not list Docker image pulls as cached content.
With the Docker-in-Docker feature the image store is a separate Docker volume (the feature mounts a named volume for `/var/lib/docker`), which in my reading is not part of the snapshot, so **a prebuild most likely will not cache the 14 GB of pulls**. This is unverified and the measurement Codespace must test it.
Prebuild storage counts against the repository owner's storage (and Actions minutes), per region and branch, so it is a cost for the project, not the visitor.
Options if it does not cache pulls: (a) a compose-based devcontainer, where the build pulls the service images (to investigate); (b) bake the images into a custom devcontainer image on GHCR (a 14+ GB image, pulled by each Codespace anyway, but from inside GitHub's network); (c) accept the pull.

## 2. Docker-in-Docker, privilege and Slurm

- Local-Slurm's `docker-compose-from-dockerhub.yml` runs `mysql`, `slurmdbd`, `slurmctld`, `c1` and `c2` with **`privileged: true`**. The image is Rocky Linux 9.3 with Slurm 21.08.6 built from source and Apptainer from EPEL. The entrypoint starts munge with `gosu`, and `sshd` runs in slurmctld (published as port 2222).
- It uses **no systemd and no cgroups**: `slurm.conf` has `ProctrackType=proctrack/linuxproc` and no cgroup task plugin, and the entrypoint starts the daemons directly. That profile works in a container without a service manager.
- Privilege is needed for Apptainer (user namespaces, loop or FUSE mounts for SIF/squashfs) in the node containers.
- The devcontainers Docker-in-Docker feature runs the devcontainer with `privileged: true` (Codespaces honours it) and starts its own Docker daemon, so privileged child containers work. Docker-outside-of-Docker would start them on the Codespace VM's daemon, where bind mounts refer to VM paths; `host.docker.internal` does not exist in either. Choice: Docker-in-Docker.
- Nested case to test: Apptainer inside a privileged container inside Docker-in-Docker (squashfs on overlayfs on overlayfs). It works on Docker Desktop and Linux hosts per the 1.8.0 acceptance; Codespaces is untested. Fallback: `--fakeroot` or unpacking SIF to a sandbox.
- Networking: the worker reaches Slurm through the `localslurm` SSH alias (`host.docker.internal:2222`, see `ssh.config.example`). The override `.devcontainer/docker-compose.codespaces.yml` adds `host.docker.internal:host-gateway` to the worker. The key pair is generated at create time inside the Codespace.
- BIOMERO.importer (excluded in the small variant) runs conversion containers with Podman inside its own container (`seccomp=unconfined`, volume `biomero-importer-containers`): another nesting level, one more reason to leave it out.

## 3. Start time and a pre-installed demo image

Estimates (the pull row is built on the upper-bound size). The README says "wait ~10 min for download" for the stack pull on a normal connection; Codespaces' network is probably faster, but extracting 14 GB of layers dominates.

| Step | Cold start estimate |
| --- | --- |
| Create Codespace, build devcontainer, start Docker-in-Docker | 2 to 4 min |
| Pull stack (10 to 14 GB compressed) | 8 to 15 min |
| OMERO first start (database init, scripts, web) | 3 to 5 min |
| Slurm Init in the UI: clone workflow repo, pull Cellpose image and build the SIF through `sbatch` (5 GB) | 10 to 20 min |
| Import 6 example images | 1 min |
| **Total to first Cellpose run** | **about 25 to 45 min** |

A Local-Slurm "demo" image with the workflow pre-installed:

- Build on `slurm-docker-cluster-base` and add the Cellpose SIF at the configured `slurm_images_path` (`/data/my-scratch/singularity_images/workflows/...`) plus the cloned workflow repo and `slurm-scripts`.
  That removes the Slurm Init row (10 to 20 min) at the cost of a bigger pull: the Cellpose image is 4.97 GB compressed, so the demo image is about 5.6 GB (base 0.6 + SIF). The saving is the SIF build and clone time, not the download.
- The v1.4.1 workflow image is large because it pins Python 3.7, Cellpose 0.7.2 and the BIAFLOWS utilities. A small CPU-only Cellpose image (a few hundred MB, to be built) would cut the pull and the build; the other NL-BioImaging Cellpose-capable images on Docker Hub are bigger (`bilayers_cellpose` 7.9 GB, `w_cisegmentation` 8.1 GB).
- Where to build: as new images in the NL-BIOMERO-Local-Slurm repository, published to Docker Hub `cellularimagingcf` next to `slurm-docker-cluster-base` (last pushed June 2025; these are not part of the NL-BIOMERO release workflow). The NL-BIOMERO `docker-image.yml` builds only its five images from the `.env` versions, so a separate release job in Local-Slurm is cleaner than extending it. Tag with the workflow version and the NL-BIOMERO release; rebuild when `.env` bumps the Cellpose version.
- The same image shortens the local quickstart (README step 3 plus the first Slurm Init).

## 4. Example data

| Option | Licence | Size | Verdict |
| --- | --- | --- | --- |
| [BBBC039](https://bbbc.broadinstitute.org/BBBC039) (U2OS nuclei, Hoechst, 200 fields, 520 x 696, 16-bit TIFF) | **CC0** | `images.zip` 77.9 MB (145 MB unzipped, about 0.7 MB per image), `masks.zip` 2.8 MB | **Chosen.** Right object for a Cellpose nuclei walkthrough; ground-truth masks allow an expected result |
| Cellpose sample images (MouseLand/cellpose) | code is BSD-3; image licences not stated per file | few MB | Not chosen: image licence unclear; the old `test_images.zip` URL returns 404 |
| IDR (for example idr0002) | mostly CC BY 4.0, per study | GB, needs Aspera/FTP or an OMERO client | Not chosen: heavier, more setup |

Import: `post-start.sh` downloads the zip once and takes the first six image files of its sorted listing (`images/IXMtest_*.tif`; the zip holds 200 images, one to three fields per well, so this is a mixed set of wells, not six fields of one well). It stops with a message if the zip has no `.tif` files. The files go into `web/L-Drive/codespaces-demo/` (git-ignored through `web/L-Drive/*`) and are imported with `omero import -T "Dataset:name:BBBC039 nuclei"` inside `omeroserver`, with a marker file per image so a re-run after a partial failure does not import duplicates.
`omero import` ships in the server image and needs no importer service. Alternative: the BIOMERO.importer UI (more representative, but adds the importer and its conversion step).
The walkthrough then follows the existing flow: select the dataset in OMERO.biomero, run the Cellpose workflow with the default settings, and open the resulting label images and ROIs. The expected output (labels per image) must be recorded from one real run; none is claimed here. Cite the dataset as the BBBC039 page asks (Caicedo et al., 2019, Nature Methods).

## 5. Port forwarding and authentication

- OMERO.web listens on 4080 (`BIOMERO_WEB_HOST_PORT`); the devcontainer forwards it and opens it in the browser. The URL is `https://<codespace-name>-4080.app.github.dev`, private to the Codespace owner by default; leave it private.
  The demo has no HTTPS of its own (`OMERO_WEB_ENV=TEST`); the Codespaces proxy terminates TLS. Check that OMERO.web accepts the `app.github.dev` origin (Django CSRF trusted origins); this is a likely first failure. If so, set `CONFIG_omero_web_csrf__trusted__origins` in the override (unverified setting name).
- Login: `root` / `omero` as in the README. Nothing secret is committed: the SSH key is generated inside the Codespace, the passwords are the repository's existing demo placeholders, and `demo.env` holds no secrets. The compose files also publish 4063, 4064 and Slurm's 2222; the devcontainer sets `otherPortsAttributes.onAutoForward` to `ignore` so only 4080 is forwarded, with `notify` (not `openBrowser`), and `post-start.sh` prints the URL once OMERO.web answers. OMERO.insight is not needed.
- Port 3000 (Metabase) is not started in the small variant.

## 6. Hosted public demo, for comparison

A hosted demo gives a one-click experience and no per-visitor quota, but we would own the risks. Data: anonymous uploads could include personal or copyrighted data, so uploads must be off or sandboxed and the dataset read-only. Compute: Cellpose on Slurm is CPU or GPU time anyone can request, so it needs queue limits, per-user quotas and a cap. Abuse: a public OMERO (its script service runs code) and a reachable Slurm are attack surface, so it needs per-session isolation, rate limiting and monitoring. Upkeep: patching, backups, resetting state, hosting cost and a named maintainer. The Codespaces route pushes all of this onto the visitor's own account, which is its main attraction; the price is the first-start time and the quota.

## Open questions for the maintainer

1. Is a 25 to 45 minute first start acceptable for a demo, given an 8-core minimum and about 14 free hours per month?
2. May we spend one 8-core Codespace session (about 2 hours, 16 core-hours) to measure pull time, `docker stats` RAM and nested Apptainer?
3. Is the Local-Slurm demo image (and a smaller CPU-only Cellpose image) worth building and publishing under `cellularimagingcf`?
4. Should the demo use the importer (more representative, more RAM and nesting) or the `omero import` shortcut?
5. Who carries prebuild storage if prebuilds help (repository owner storage and Actions minutes)?

## Proposed follow-up stories (under #151; the maintainer decides which to create)

No issues were filed from this spike.

1. **Measure in a real Codespace** (8-core): pull time, cold start, `docker stats`, nested Apptainer, OMERO.web through `app.github.dev`, whether a prebuild keeps the Docker-in-Docker image store, and that the six separate `omero import -T "Dataset:name:BBBC039 nuclei"` runs land in one dataset (not six). Update this page with n and ranges.
2. **Local-Slurm demo image** with the pre-installed Cellpose workflow and scripts; release job and tags in NL-BIOMERO-Local-Slurm (which has no release yet: [NL-BIOMERO-Local-Slurm#3](https://github.com/NL-BioImaging/NL-BIOMERO-Local-Slurm/issues/3)). It shortens the local quickstart, but the quickstart text itself is owned by [#154](https://github.com/NL-BioImaging/NL-BIOMERO/issues/154) (Quickstart from the latest release), which also tracks referencing Local-Slurm by release; this story only supplies the image. [#75](https://github.com/NL-BioImaging/NL-BIOMERO/issues/75) (rewrite of the installation instructions and compose scenarios, blocked) would absorb both later.
3. **Small CPU-only Cellpose workflow image** (or smaller SIF) to cut the 5 GB pull.
4. **Cellpose walkthrough** (FAIR item 6.3, already an item of #151): user-guide page on BBBC039 with the expected output recorded from a real run.
5. **Promote `.devcontainer/codespaces-demo/` out of experimental**: README link, administrator docs page, CSRF origin setting, pin Local-Slurm to a release tag and image versions instead of the default branch and `:latest` (last pushed June 2025), idle-timeout guidance.
6. **Decide on a hosted demo** only if the Codespaces start time proves unacceptable; start with a risk review.

## Files in this PR

`.devcontainer/codespaces-demo/devcontainer.json`, `post-create.sh`, `post-start.sh`, `demo.env`, `docker-compose.codespaces.yml`: experimental, untested in a Codespace, not linked from the README. The config is a named, opt-in one: there is no `.devcontainer/devcontainer.json`, so "Create codespace" and "Reopen in Container" do not apply it by default; the picker offers it by name. `demo.env` only overrides demo flags on top of the repository `.env`, which keeps the pinned versions.
