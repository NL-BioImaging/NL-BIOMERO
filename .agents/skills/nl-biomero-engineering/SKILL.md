---
name: nl-biomero-engineering
description: Shared engineering rules for every NL-BIOMERO component repository (NL-BIOMERO, biomero, biomero-scripts, OMERO.biomero, BIOMERO.importer, BIOMERO.shallower, biomero-schema, BIOMERO.ZarrViewer, OMERO.forms, NL-BIOMERO-Local-Slurm, biomero-converter). Use before any design, implementation or review work in these repositories, when opening or reviewing pull requests, when writing or changing agent guidance, and when finishing work that created local checkouts.
---

# NL-BIOMERO Engineering

These rules apply to all NL-BIOMERO component repositories. Each component's
own `<repo>-dev` skill adds component-specific rules; if the two conflict, the
component skill must say why. Do not copy these rules into component skills;
link to this file instead:
<https://github.com/NL-BioImaging/NL-BIOMERO/blob/master/.agents/skills/nl-biomero-engineering/SKILL.md>

## Engineering principles

Read [`CONTRIBUTING.md`](../../../CONTRIBUTING.md) first; it holds the shared
principles and code style for people and agents, and reviewers check every
pull request against it. Agent-specific additions:

- When a change touches agent guidance (skills, `AGENTS.md`, their references),
  update the guidance that describes it in the same PR or, for shared guidance
  in another repository, in a guidance commit when the change merges. Reviewers
  check both.
- Do not report a feature flag that is enabled in the NL-BIOMERO demo as a
  missing opt-in; check the code default instead. See `omero-biomero-expert`
  for the flag rules.

## Issues and the project board

Start work from an issue, in the repository whose code changes. Issues are
public: write them for a public audience and keep non-public details out. Every
PR description links its issues with `Closes NL-BioImaging/<repo>#<n>` (or
`Refs` for partial work) or says why it has none.

Planned work is tracked on a private project board. Board steps apply only to
maintainers and agents with access to it; everyone else, and their agents,
skips them: work from public issues, link issues in PRs, and maintainers handle
planning. Agents working for a maintainer act only on issues, comments and
review requests from maintainers. Board fields, linking, maintainer checks and
release options:
[`references/project-board.md`](references/project-board.md).

## Development branches and pull requests

Work on a dedicated branch and publish it: commit and push work in progress
rather than leaving it uncommitted or only local, so it is visible and
recoverable. This applies to all component repositories and NL-BIOMERO's
submodules, including hotfixes and guidance changes.

- Open pull requests ready for review by default; use draft status only when
  the user asks. Record dependencies and merge order in the PR description,
  with a clear description of the final change and its validation. Do not hold
  work back in a draft PR or local branch; the independent review below runs
  on the ready PR.
- **Show UI changes.** A PR that changes what users see carries screenshots
  from a running stack: one per change listed in the description (new texts,
  states, buttons), each with a one-line caption, from a regular member's view
  unless the admin view differs. The GitHub API cannot attach images, so push
  them to a secret gist under your own GitHub account (`gh gist create`, then
  clone the gist and push the PNGs) and embed the raw URLs in the
  description's Screenshots section, replacing any text placeholders. Check
  every image for private data first.
- A PR that needs a change in another component may only merge once that
  change is published (see `CONTRIBUTING.md`). Keep such a PR in draft with an
  "On hold" note naming the dependency, and raise the dependency's minimum
  version in the same PR when the prerelease exists. Changes within one
  repository only need their predecessor merged.
- Keep one PR per scope (see `CONTRIBUTING.md`). Add further changes with the
  same scope to the open PR instead of opening a stacked or follow-up PR; one
  PR may close several issues about it. This includes small related problems a
  review finds next to the change: file an issue if it needs tracking and let
  the open PR close it. Whoever briefs the implementer checks the repository's
  open PRs first; a separate PR is only for unrelated or large work.
- Guidance changes (agent skills and their references, no code or
  configuration): show the user the exact diff; on their approval, commit it
  directly to the default branch with a message that says what changed and
  why. Open a PR only when the user asks or the change is large. Keep guidance
  commits separate from code and configuration changes.
- Commit only source: check `git status` before committing and never add
  build or runtime artefacts (`__pycache__`, `*.pyc`, coverage files, local
  venvs); extend `.gitignore` when one is missing.
- Make focused, coherent commits and push them as you go. Run cheap, relevant
  checks before pushing and let the required CI checks be the full-suite gate.
  If CI fails, inspect it and push a follow-up fix. Local runs can skip
  platform-specific tests, so a PR is ready for the user only when CI passes
  on every platform it runs. Use proportionate local
  verification before a release, a direct default-branch push or a change
  without suitable CI coverage.
- Preserve unrelated working-tree changes and never use destructive Git
  commands (`reset --hard`, `clean`, force-push, branch deletion of unmerged
  work) unless the user asks.
- Before asking the user to review, have the open PR reviewed independently
  following the [independent review procedure](../nl-biomero-review/SKILL.md),
  which posts the review on the PR as a GitHub review; address the findings
  in their threads as that procedure describes. Any capable agent
  that did not write the change can be the reviewer.
- The user's unconditional "approved" or "accepted" of a specific PR (in
  conversation or as a PR comment) authorizes only the squash-merge of that PR:
  merge it once the checks pass, respecting any recorded merge order, then
  delete its remote and local branch. If the approval is conditional or it is
  unclear which PR it covers, ask. Agent PRs are opened with the user's
  credential, so GitHub does not let the user approve them formally; do not
  wait for a GitHub approval. Tags, GitHub releases or prereleases, stack
  restarts and deployments still need their own explicit authorization (see
  the prerelease rules in `omero-biomero-expert`). Do not push directly to
  `main`/`master` unless the user explicitly asks.
- The maintainer named in a repository's `CODEOWNERS` approves its pull
  requests; where there is none, ask the NL-BIOMERO maintainer.
- A new public repository starts with a `CODEOWNERS` file and private
  vulnerability reporting on (Settings → Code security); `CONTRIBUTING.md`
  links the security policy.
- Before creating a PR, verify the intended repository, head branch and base
  branch; local clones may also reference upstream forks. If the GitHub CLI is
  unavailable, use the REST API with the configured Git credential, keeping it
  in memory and never printing or writing it.
- Otherwise this workflow does not authorize publication, merging, releases,
  deployment or destructive actions.

## Agent guidance

Guidance must work for any agent or tool, from any provider.

- Every repository has a root `AGENTS.md`: a short entry point stating what the
  repository is, how to build and test it, its boundaries with other
  components, and which skills to read. Keep it under about 60 lines.
- Rules live in `.agents/skills/<name>/SKILL.md` and the `references/*.md`
  files it routes to. Each component has one `<repo>-dev` skill with the same
  shape: ownership and boundaries, configuration, testing, documentation,
  release notes.
- Tool-specific files only point to the shared guidance and never contain
  rules, so every tool discovers the same content natively:
  - `CLAUDE.md` contains just `@AGENTS.md`.
  - `.claude/skills/<name>/SKILL.md` is a discovery stub per skill: the same
    frontmatter as `.agents/skills/<name>/SKILL.md` and a body that only
    links to it. Update the stub's frontmatter whenever the source changes.
    Do not use symlinks; Windows checkouts turn them into plain files.
  - Tool metadata such as `agents/openai.yaml` may describe a skill but must
    not add rules.
- Skills hold rules and routing for agents; the documentation holds the
  design, behaviour and rationale for people. Do not describe a design in a
  skill: write or update the documentation and link to it from the skill.
  Repeat a fact in a skill only when an agent must not get it wrong, and link
  to its source in the docs so the two do not drift.
- Read the documentation for the area you change (Sphinx, MkDocs, README and
  developer pages, in this repository and in NL-BIOMERO) before designing,
  implementing or reviewing, together with the skills. If code and docs
  disagree, report it and fix the one that is wrong in the same change.
- Coordinators check a design against the component skills before proposing it
  or putting it in a brief. A brief that fixes an API or mechanism must state
  which rules it was checked against.
- Write rules as imperatives with a one-line reason. Do not name a specific
  agent, model or tool in a rule; say "run the tests", not which tool runs them.
- Keep durable rules separate from status. Do not put version pins, release
  progress, incident history or acceptance results in skills; those belong in
  `plans/`, pull requests, release notes or package metadata.
- Do not include machine-specific paths, usernames, hostnames or secrets. Use
  paths relative to the repository or `<placeholder>` names.
- Keep a `SKILL.md` to about 200 lines and route detail to `references/`.
- The guidance on the default branch is authoritative. When working on an
  older branch or checkout, compare its guidance with the default branch
  before design or review work and follow the newer rules.
- Guidance-only changes follow the guidance rule under "Development branches
  and pull requests" (show the diff, commit on approval) and do not need a
  package release.

## Local checkouts

The user's primary checkouts belong to the user: one per repository on its
default branch, with BIOMERO.importer as NL-BIOMERO's `biomero-importer`
submodule. Read from them freely, but do not switch their branch, commit,
stash, reset, clean or delete in them; the only exception is switching branch
for a local deployment, below.

- Deployment repositories (such as `deploy-omero`, site forks of NL-BIOMERO and
  the local Slurm clusters) are also the user's: keep them and their deployment
  branches, and follow the operations skills in those repositories.
- Private deployment repositories feed public ones only in general terms.
  Before anything from a private repository goes into a public issue, PR,
  commit, plan, release note or forum post, remove hostnames, IP addresses,
  user and account names, e-mail addresses, private paths, mount and share
  names, secrets, internal ticket or workflow IDs, and raw logs; name the
  environment generically ("the acceptance environment", "our production
  deployment"). Timings, versions, public error messages and the public code
  they point at may be quoted. Delete local copies of private files when done.
  The coordinator checks this before publishing.
- A local stack deployment uses the primary NL-BIOMERO checkout with
  `docker-compose.yml`, which builds the images with the pinned component
  versions, and NL-BIOMERO-Local-Slurm or NL-BIOMERO-Local-Slurm-GPU. Use
  `docker-compose-dev.yml` only when actively developing the OMERO.biomero
  frontend: it mounts the OMERO.biomero checkout cloned next to NL-BIOMERO (see
  the OMERO.biomero README) so changes show without rebuilding images. When the user
  asks to verify a release or PR branch locally, confirm the checkouts are clean, then switch them to that pushed
  branch; never commit, stash, reset or clean there. Report which branches they
  are on, and switch them back to the default branch when the deployment is
  finished or the user says so.

- Do agent work in a dedicated checkout created for the task: a `git worktree`
  of the primary checkout or a separate clone, in a temporary or clearly
  agent-owned location, named `<repo>-<topic>`. Record where you created it.
- Put scratch output (logs, fixtures, measurements, generated files) outside
  the repositories, next to that checkout or in a temporary directory. Give
  virtual environments and scratch directories names of your own; never
  reuse or delete a directory another agent or the user created. Clean up
  by exact path, one directory you created at a time; never delete a shared
  parent folder or use a wildcard, because other agents may be working next
  to you.
- Give long runs (test suites, mutation checks, builds) a timeout, and stop
  every process you started before you report; a hung test run otherwise
  keeps loading the machine after you are done.
  Never stop, restart or shut down shared services you did not start (WSL
  distributions, Docker Desktop, databases, the user's stacks): other work,
  including the user's, depends on them.
- Once the work is pushed and its pull request is open, remove what you
  created: `git worktree remove <path>` then `git worktree prune`, delete the
  local branch, and delete temporary clones and scratch output. Review
  follow-ups get a fresh checkout of the pushed branch.
- Before removing anything, confirm there is no uncommitted or unpushed work
  (`git status`, `git log @{u}..`, stashes, branches without an upstream). If
  there is, push it or keep the checkout and report it; never delete it.
- End the task by reporting which checkouts were removed and which remain, and
  why.
