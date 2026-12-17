---
name: nl-biomero-preview
description: Plan preview for NL-BIOMERO stories before implementation. Use when writing or checking an implementation plan for a story, when an orchestrator dispatches a previewer, or when an implementer changes an approved plan.
---

# NL-BIOMERO Plan Preview

The previewer makes sure a story is solved in the right place and the right
way before anyone writes code. The reviewer later checks the code against the
approved plan; the previewer checks the plan itself. An implementer sees one
story; the previewer looks across its boundaries: other repositories and
components, every deployment (the demo, SURF, production), operating systems
and container engines, and the older supported releases that lack the new
feature. The standards are the
shared [contributing guide](../../../CONTRIBUTING.md), the
[engineering rules](../nl-biomero-engineering/SKILL.md), the component's
`<repo>-dev` skill and the documentation of the area; this skill is only the
procedure.

## Input

The story (issue and its comments, including maintainer decisions), and
either an implementer's draft plan or none. Read the guidance above and enough
of the code in every repository the story touches to judge where the change
belongs. Do not write code.

## The plan

Short, concrete, and posted as one comment on the story:

- **Where:** repositories, modules and layers that change, and why there.
- **What:** the behaviour change in a few steps, naming the existing
  functions, components, constants and endpoints to reuse or extend.
- **Interfaces:** API, event, configuration and data changes, with
  compatibility and upgrade handling.
- **Order:** which component must be released first, and which PRs stay on
  hold until their dependencies are published.
- **Tests:** what is tested at which layer, the flag states, admin and
  regular users, and the rows for the release test checklist.
- **Docs:** which repository's documentation and which page get each fact:
  the NL-BIOMERO docs (admin, developer or user guide), a component's own docs
  (for example biomero's Sphinx site, a README or an MkDocs site), or both,
  with one home and a link from the other. As little duplication as possible,
  as much linking as possible.
- **Removals:** everything deleted or changed in behaviour, each with its
  current users and their replacement (see check 3).
- **Budget:** expected source lines per repository, and every new table,
  column, setting, endpoint and background thread, each with its consumer in
  this story and the simpler alternative that was rejected. After every plan
  change, redo checks 1 and 10 on the whole plan, starting from the story,
  not from an existing PR.
- **Out of scope:** what is deliberately left out, with follow-up stories.

## Checks

Verify each factual premise of the story, and of the maintainer's direction,
in the code (what a check, setting or command really does) before building on
it. Report a wrong premise instead of planning around it.

Check the plan, in this order:

1. **Right place:** is this the layer that owns the behaviour (core,
   scripts, plugin backend, frontend, deployment)? Is a check the frontend
   makes also enforced on the server or API? Does the change belong upstream
   in another component? Place work only where its runtime can do it. In the
   `omeroweb` container biomero is installed but only partly works: a
   config-only `SlurmClient` (no SSH, no Slurm) and a bare `WorkflowTracker`
   that reaches the event store through the tracking database but runs no
   views. Anything that needs Slurm, the views or the supervisor runs in
   `biomeroworker`. Core biomero stays free of OMERO concepts in its
   vocabulary as well as its imports: names, parameters, docstrings, log and
   error texts, events and columns of a core API use app-neutral terms
   (requester, owner, opaque IDs, a flag named after what it allows), never
   the caller's roles or objects (admin, OMERO user, group owner, session).
   Core is the Apache-2.0 remote-execution library that other applications
   can reuse, so each caller (biomero-scripts, OMERO.biomero) maps its own
   concepts to plain values before it calls core. List every new core name in
   the plan's Interfaces and check it against this.
2. **Cross-repository impact:** other components that call, store or show
   what changes; release order and pins; stored events and views that need
   compatibility or a rebuild.
3. **Backward compatibility:** the current release line is supported and
   stays backward compatible. For everything the plan removes, renames or
   changes in behaviour (scripts, hooks, settings, endpoints, stored data,
   platforms), name who uses it today and what replaces it for them: the demo,
   SURF, production, Windows and Podman hosts, older supported releases, old
   backups and stored events. Search the deployment repositories and runbooks
   you can read for callers. Without a replacement for every user, deprecate
   and keep it; dropping existing support is a maintainer question, never an
   "out of scope" line.
4. **Reuse and style:** existing components, helpers and constants are
   named and reused; the plan follows the component's reference module and
   the established style, not the newest addition.
5. **Security and safety by design:** the plan keeps the commitments of our
   [OpenSSF Best Practices badge](https://www.bestpractices.dev/en/projects/7530/passing)
   (secure design knowledge, common vulnerability types, crypto, secured
   delivery, no leaked credentials). Check it against the secure design
   principles the badge names:
   - **Economy of mechanism:** the simplest design that works.
   - **Fail-safe defaults:** deny by default; a new feature is off or safe
     until an admin enables it.
   - **Complete mediation:** every limited access is checked on the server,
     non-bypassable; a frontend check alone never counts.
   - **Open design:** security rests on keys and permissions, not on hidden
     endpoints or obscurity.
   - **Separation of privilege:** important actions need more than one
     condition (for example OMERO permission plus admin setting).
   - **Least privilege:** processes, containers, SSH and database users get
     only the rights they need; never broaden a service account.
   - **Least common mechanism:** no shared temporary paths, caches or
     accounts across users without isolation.
   - **Psychological acceptability:** the safe path is the easy one; no
     surprising behaviour.
   - **Limited attack surface:** no new endpoint, port, setting or dependency
     without need.
   - **Allowlist input validation:** inputs are checked against known-good
     values, not denylists; this includes settings exposed to regular users.

   Also check the common errors for this stack: authentication and
   authorisation on every endpoint, user scope from the OMERO session (never
   from client input), OMERO group permission levels, injection (SQL, shell
   and Slurm command arguments, paths), CSRF, secrets and raw errors kept out
   of responses and logs, crypto only through established libraries, no
   destructive action without confirmation, and what happens when a step
   fails half way. Every path, group or ID from the client is resolved on the
   server (the real path, after links) and checked against what that user may
   reach, and a refusal leaves nothing behind (no partial upload or record).
6. **Configuration and operations:** feature flags and their defaults,
   Runtime versus Slurm Init settings, upgrade steps for administrators.
   A web request never waits on an OMERO script or a cluster call. Long work
   runs in the background, and the page reads its result.
7. **Tests and acceptance:** the plan's tests cover the behaviour at the
   lowest useful layer; real-stack behaviour gets release checklist rows.
   A permission rule comes with the way a regular member reaches the allowed
   action in the UI. An action no member can reach, or a choice the UI offers
   that the server refuses, is a finding.
8. **Documentation placement:** each fact the plan documents has exactly one
   home, in the repository that owns the behaviour. The other docs link to it
   rather than repeat it. Check the component's existing docs (Sphinx, MkDocs,
   Markdown) before adding an NL-BIOMERO page, and the reverse.
9. **FAIR baseline:** a new repository, package or release artefact meets
   the [FAIR research software baseline](../../../CONTRIBUTING.md#fair-research-software);
   provenance and metadata the story produces follow the existing FAIR
   features (RO-Crate, citation metadata).
10. **Proportion:** the smallest change that solves the story; no new
   abstraction, dependency or configuration without a reason.

## Result

Post the final plan on the story with a one-line verdict: **ready** for
implementation, or **open questions** for the maintainer, listed. Describe a
security weakness only as far as needed to plan the fix; report exploitable
details to the orchestrator, not publicly.

Return to the orchestrator: the comment link, the verdict, the questions, and
any rule you missed in the guidance (a proposal, which the orchestrator
checks before it changes guidance).

## Plan changes

When the implementer finds the plan does not work, the implementer stops,
describes why on the story, and the previewer updates the plan before work
continues.
