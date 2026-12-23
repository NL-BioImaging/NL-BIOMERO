# NL-BIOMERO

Runnable Docker Compose demonstration of the BIOMERO stack (OMERO.server/web,
OMERO.biomero, BIOMERO analyzer/importer/converter, Metabase) and the source for
the project's Docker Hub images. Not a site's production deployment.

## Read first

1. [`CONTRIBUTING.md`](CONTRIBUTING.md): the contributing guide, process and
   code style shared by all NL-BIOMERO repositories. Read it first.
2. Agent procedures shared by all component repositories:
   [`.agents/skills/nl-biomero-engineering/SKILL.md`](.agents/skills/nl-biomero-engineering/SKILL.md)
3. Independent PR review procedure:
   [`.agents/skills/nl-biomero-review/SKILL.md`](.agents/skills/nl-biomero-review/SKILL.md)
4. Plan preview before implementation:
   [`.agents/skills/nl-biomero-preview/SKILL.md`](.agents/skills/nl-biomero-preview/SKILL.md)
5. Orchestrator role (stories, subagents, release coordination, memory):
   [`.agents/skills/nl-biomero-orchestrator/SKILL.md`](.agents/skills/nl-biomero-orchestrator/SKILL.md)
6. Stack, deployment, documentation and release runbook:
   [`.agents/skills/omero-biomero-expert/SKILL.md`](.agents/skills/omero-biomero-expert/SKILL.md)
   and the `references/` it routes to.
7. The documentation in `docs/` for the area you change: it describes the
   design and its rationale, which the skills link to rather than repeat.

## Layout

- `docker-compose*.yml`, `deployment_scenarios/`: stack definitions.
- `.env`, `.env.shared`: demo feature flags and component versions.
- `web/`, `biomeroworker/`: image builds, `slurm-config*.ini`, processor override.
- `biomero-importer/`: git submodule (BIOMERO.importer).
- `docs/`: Sphinx documentation. `plans/`: release plans and acceptance records.
- `scripts/acceptance/`: reusable acceptance runners.
- `scripts/backup.sh`: the supported backup (`docs/sysadmin/backup-restore.rst`).

## Build and check

- Docs: `cd docs && sphinx-build -b html . _build_local` (current branch only).
- Stack: `docker compose up -d --build`; see the runbook before rebuilding.
- Backup script: `shellcheck scripts/backup.sh` and
  `python -m unittest discover -s scripts/tests` (Linux; no stack needed).
- Nginx proxy confs: `python -m unittest scripts.tests.test_nginx_resolver`
  (needs a container engine; throwaway network, no stack).
- CI: `.github/workflows/` builds the docs and the Docker images.

## Related repositories

All NL-BIOMERO repositories, their purpose and licence are listed in
[`CONTRIBUTING.md`](CONTRIBUTING.md#licence-of-contributions).
