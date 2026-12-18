# Contributing to NL-BIOMERO

Thanks for helping! This guide applies to all NL-BIOMERO repositories:
[NL-BIOMERO](https://github.com/NL-BioImaging/NL-BIOMERO),
[biomero](https://github.com/NL-BioImaging/biomero),
[biomero-scripts](https://github.com/NL-BioImaging/biomero-scripts),
[OMERO.biomero](https://github.com/NL-BioImaging/OMERO.biomero),
[BIOMERO.importer](https://github.com/NL-BioImaging/BIOMERO.importer),
[BIOMERO.shallower](https://github.com/NL-BioImaging/BIOMERO.shallower),
[biomero-schema](https://github.com/NL-BioImaging/biomero-schema),
[BIOMERO.ZarrViewer](https://github.com/NL-BioImaging/BIOMERO.ZarrViewer),
[OMERO.forms](https://github.com/NL-BioImaging/OMERO.forms),
[NL-BIOMERO-Local-Slurm](https://github.com/NL-BioImaging/NL-BIOMERO-Local-Slurm) and
[biomero-converter](https://github.com/NL-BioImaging/biomero-converter).
A repository may add its own `CONTRIBUTING.md` with its setup and test
commands; until it does, find how to build and test in its `README.md` and
`AGENTS.md`.

## TL;DR

- Open or pick an issue first; one pull request per piece of functionality,
  with `Closes #<n>` in the description.
- Add or update tests with every fix and feature; CI must pass, and coverage
  should go up, not down.
- Follow the [code style](#code-style) below; AI agents can apply it for you.
- Every pull request gets an independent review, then a maintainer approves
  and merges it.
- AI agents are welcome and encouraged; you are accountable for what you
  submit.
- Releases are cut by maintainers; the GitHub release tag is the version.
- Your contribution is licensed under the licence of the repository you
  contribute to (see the [table](#licence-of-contributions)); there is no CLA.

## Issues and questions

Report bugs and ideas as GitHub issues in the repository whose code changes.
Changes spanning several repositories start as an issue in NL-BIOMERO.
Maintainers triage new issues into their planning; you will see the outcome on
the issue. Questions about using BIOMERO are welcome on the
[image.sc forum](https://forum.image.sc/tag/biomero) too.

## Pull requests and review

1. Branch from the default branch, keep the change focused, push early and
   open the pull request ready for review. One pull request covers one piece
   of functionality in one repository; logging, readability fixes and tests
   for that functionality belong in the same pull request.
2. CI runs on the pull request and must pass; where configured (currently
   biomero) it also reports lint findings and coverage.
3. An independent reviewer (a colleague or an AI agent that did not write the
   change) posts a review on the pull request; the author resolves every
   blocking and should-fix point.
4. A maintainer does the final review, approves and squash-merges.

A pull request that needs a change in another component merges only after
that change is published: components install each other from PyPI or a
released container, not from another repository's default branch.

## Using AI agents

We develop with AI coding agents and encourage you to do the same: point your
agent at this file, the repository's `AGENTS.md` and the skills it lists, and
it will follow our style and process and add the tests. Whoever opens the pull
request is accountable for it: you understand the change and can explain it.
Never paste credentials or non-public data into an AI tool.

The skills also contain procedures for maintainers, such as planning on the
private NL-BioImaging project board and releases. Those steps apply only to
maintainers (and their agents) with access to that board; everyone else, and
their agents, skips them: work from public issues, link the issue in your pull
request, and maintainers handle planning and releases.

## Code style

Reviewers check every pull request against these principles. Readable code is
what makes review possible: when functions, variables and grouping say what
the code does, a reviewer can see the approach and disagree with it. Code that
has to be traced value by value hides its design from review, so readability
is a requirement, not polish.

### Principles

- Keep it simple. Prefer the smallest change that solves the problem; do not
  add layers, frameworks, options or abstractions for hypothetical needs.
- Size safeguards to the real threat. Do not add checks against actors who
  already have equal or greater access (for example, whoever can submit
  import orders can already import any data); state the trust assumption in
  the docs instead.
- Reuse before adding (DRY). Extend the component's existing modules, helpers
  and patterns instead of building a parallel implementation; add an optional
  parameter to an existing function rather than a second code path that must
  be maintained separately. Generic operations (submitting a scheduler job,
  running a remote command, looking up workflow tasks) live once, in the main
  or helper classes, so every feature uses the same site configuration and
  future features reuse them. Put behavior in the component that owns it and
  keep workflow decisions in the callers rather than in shared libraries. Do
  not add a module for one function or one setting: put it in the existing
  module that owns the concept (its constants, its feature module). A new
  module needs a reason in the pull request description, and reviewers check
  it.
- Leave the code cleaner than you found it (the boy scout rule). When a
  change touches code, clean up what you pass along the way: names, literals
  that should be constants, duplication, formatting. Style-only cleanup never
  needs a release of its own; it ships with the next functional change, or
  waits on the default branch in its own pull request until a release happens
  anyway.
- Match the existing style, in everything you add: code, frontend,
  documentation, configuration and tests. For code that means its naming,
  structure, error handling, logging and test style; for docs and frontend,
  the existing layout, components, icons and wording. New work should look
  like it was written by the same team. Follow the established style (what was
  there before the current release), not the most recent addition: if recent
  additions already differ, align them with the established style. A new
  module follows the package's established modules, not only its own file: the
  same docstring format, type hints, naming and quoting. Each repository's
  `AGENTS.md` and development skill name its reference module.
- Keep functions focused and readable. Split long functions with many exits
  or mixed responsibilities. A function should read as a short sequence of
  well-named steps and decisions, with each step extracted into a named
  sub-function.
- Name things by what they are or do. Functions say what they do
  (`sha256_of_json`, not `_canonical_digest`; not `run`, `_batch` or
  `_check`), and the variable holding a result says what it means
  (`canonical_digest = sha256_of_json(...)`). Name conditions and items that
  drive decisions (`shallower_already_completed`, `existing_task`) instead of
  reusing `matches[0]`; store a repeated expression once in a named variable.
  Give non-trivial commands and queries a named variable before running them.
- Define every name that scripts and components call each other by once, in
  the `biomero.constants` module of the biomero core library: script
  parameter and output names, launcher parameters, file names, namespaces.
  Scripts, the NL-BIOMERO processor and OMERO.biomero address each other's
  parameters by these names as plain strings, so `biomero.constants` gives them
  one place to look them up. Never repeat such a name as a string literal in
  your code; import the constant instead. Reviewers flag every literal that
  names another script's or component's parameter, output or key. biomero-schema
  holds cross-component data models. Copies kept in step by a test still
  drift.
- Do not hardcode values that may change, such as versions, contract numbers,
  paths, names and limits. Define them as constants at the top of the module
  or class (shared constants in the component's constants module) and expose
  them as function parameters that default to those constants, so they can be
  changed without editing function internals. Add such a parameter only where
  it is passed down from the public entry point; a parameter no caller can
  reach is dead code.
- Comment what a reader cannot infer: why a branch exists, and what an
  unfamiliar tool or system call does (for example `flock`, the Linux file-locking
  command) and whether its availability is checked at setup.
- Log every decision. Each branch that chooses a path (enabled or disabled,
  reuse or fresh, keep or remove, retry or fail, local or remote) logs what it
  decided and why, at least at DEBUG; actions that change or delete data, or
  run remote work, log at INFO. Errors are logged with context, never silently
  swallowed. Someone reading the logs must be able to tell what happened. A
  feature that is simply switched off is the normal path: log that skip at
  DEBUG, and use WARNING when a feature is enabled but cannot run, so results
  silently fall back. Either log an error or raise it with its context, not
  both; the code that handles the exception logs it once, with its traceback.
- Log every step of a multi-step or long-running operation (transfer, copy,
  extraction, import, rebuild): its start and end, with the size or count it
  handled, at least at DEBUG. The log timestamps then show where the time goes
  and where an interrupted run stopped; no separate timing code is needed.
- Prefer typed structures over free-form dicts and string keys for state
  that crosses functions or components.
- Give every setting one source, one reader and one parser. Other code and
  components receive the parsed value instead of reading the environment or
  INI again; values that must match across components come from that single
  source.
- State behavior changes. A pull request described as logging-only,
  refactoring or style must not change behavior; list any deliberate change in
  the description.
- Start every source file with the licence header used by its repository,
  naming the licence in the repository's `LICENSE` file (see the
  [table](#licence-of-contributions)). A new file carries the year it was
  written and points to the existing `LICENSE` file.

### Python

Use one Python style across all NL-BIOMERO repositories, modelled on BIOMERO
core (`biomero/slurm_client.py`): Google-style docstrings (summary line,
`Args:` as `name (type): description`, `Returns:`, `Raises:`), type hints on
every signature, f-strings (also in log messages; use other forms only where
an f-string does not work) and double quotes. New components start in this
style; reviewers comment on deviations. Where this section says nothing, follow the
[Google Python Style Guide](https://google.github.io/styleguide/pyguide.html),
with a line length of 127 characters, as the lint step uses. A long string,
such as an f-string, log message or URL, may run past that limit rather than
be split mid-sentence.

### Compatibility, data and configuration

- Treat persisted files, events, database rows, command-line output and
  public function signatures as contracts between components. Before changing
  one, find every reader in all repositories; a refactor keeps them
  compatible, and a deliberate change keeps old callers working (for example
  with a deprecated alias) or is called out in the release notes. Pin
  persisted formats with a test. Before calling a name "prerelease-only" or
  unused, check the stable release tags of every repository, not only the
  current branches: a stable release keeps calling it until users upgrade.
- Avoid changing stored data (the event store, database tables), even when
  the change could be automated: every stored-data change is a migration risk
  for every install and can make a downgrade impossible. Prefer a design that
  needs none. When one is unavoidable, add new events instead of changing
  existing ones; never rename or remove event classes, their attributes or
  aggregate classes; give new constructor parameters defaults; initialise new
  aggregate attributes so old histories replay; use upcasters (see the
  biomero event-sourcing docs) only as a last resort; and plan any view-table
  change as a rebuild. Test that a history written by the previous release
  still replays, and state in the pull request and release notes what changed
  and whether a downgrade still works.
- Write files only into BIOMERO's own folders (`.processed`, `.analyzed`).
  Users agree not to touch those folders, and BIOMERO in turn never writes
  into user folders, not even hidden metadata next to an input that is used
  in place: users may move or delete their own data at any time. Keep such
  metadata under a BIOMERO folder, keyed by the input's location, or in OMERO.
- Backward compatibility means supported deployments keep working; it does
  not mean every new feature must support older execution paths. Where a
  feature's prerequisites are missing (for example, Zarr result handling needs
  the importer together with BIOMERO core), leave the feature disabled and log
  why, instead of retrofitting it into those paths.
- Fixes to core functionality and resilience are not features. A fix (for
  example, recovering from a dropped SSH connection) is on by default, applies
  to every path that has the problem and keeps existing installs working;
  give it one code path, not an on/off fork beside the old code. Settings
  such as timeouts tune it, and zero turns retrying off within the same path.
- Make external commands a fix or feature depends on configurable, with a
  sensible default, in the same way as the zip command: a site can name an
  equivalent tool. Check at setup that the configured command exists and log
  what is missing.
- New features are off in code and on in the NL-BIOMERO demo. A missing,
  empty or false flag leaves a feature disabled, because existing servers
  upgrade components without adding new flags. The NL-BIOMERO `.env` and
  `.env.shared` are the flagship demo for clean installs and the setup we test
  on: they enable every feature, and everything must work there.
- Pin dependency versions for reproducible builds, but do not let pins go
  stale: a pull request that adds or changes a pin uses the latest compatible
  release, and each release moves pins to the latest patch and compatible
  minor versions, so security fixes are not missed.

### Documentation

- Write each page for one audience, and put it in that section of the
  NL-BIOMERO documentation: **System Administration** says what an
  administrator enables and configures, and its consequences; the **Developer
  Guide** explains how a feature works; the **User Guide** says what a
  researcher does in the interface. Every fact has one home page; other pages
  link to it. Describe the behaviour, not its history: do not name planned or
  unreleased versions, prereleases, pull requests or internal process notes.
  The detailed rules are in the
  [documentation guidance](.agents/skills/omero-biomero-expert/references/documentation.md).
- Documentation is part of a feature. When a feature is disabled for a
  release, withdrawn or removed, hide or remove its documentation pages and
  navigation (Sphinx, MkDocs, READMEs, UI help) in the same change, so the docs
  describe only what users can use.
- Keep the documentation factual, including diagrams and file trees. A change
  to a design, file, contract or behaviour updates the affected text and
  diagrams in the same change, because the docs are versioned with the
  release and readers rely on them to match that version.
- READMEs and user documentation do not state component versions (no `>=`
  floors, never prereleases): they are for users, and the release pins define
  which versions work together. Say what is needed, not which version has it.
- Every NL-BIOMERO component's README points back to the starting point.
  Directly under the title (after its badge line, if any), put the BIOMERO 2.0
  banner. A component that only makes sense inside the stack uses this one,
  exactly:

  > 🚀 **This package is part of <img src="https://raw.githubusercontent.com/NL-BioImaging/OMERO.biomero/refs/tags/v1.2.1/webapp/src/img/biomero-logo.svg" alt="BIOMERO" height="16" style="height:16px; width:auto; vertical-align:middle;"> BIOMERO 2.0** — For complete deployment and FAIR infrastructure setup, start with the [**NL-BIOMERO Documentation**](https://nl-bioimaging.github.io/NL-BIOMERO/) 📖

  Tools that also work on their own (biomero-converter, BIOMERO.ZarrViewer, the
  Bilayers workflows) use the standalone banner instead, exactly:

  > 🧩 **Standalone tool, also integrated in <img src="https://raw.githubusercontent.com/NL-BioImaging/OMERO.biomero/refs/tags/v1.2.1/webapp/src/img/biomero-logo.svg" alt="BIOMERO" height="16" style="height:16px; width:auto; vertical-align:middle;"> BIOMERO 2.0** — Use it on its own (see below), or as part of a complete FAIR infrastructure: see the [**NL-BIOMERO Documentation**](https://nl-bioimaging.github.io/NL-BIOMERO/) 📖

  The component's code owner decides which type applies. Add a new component
  to the front page of the NL-BIOMERO documentation
  (`docs/index.rst`: version badge, repository link and licence), so readers
  find every component from one place.
- Document every file BIOMERO writes (sidecars, manifests, markers,
  journals) in the file reference (NL-BIOMERO
  `docs/developer/biomero-files.md`), so someone who finds such a file can
  look up what it is, who writes and reads it, and whether it is safe to
  remove. Adding, moving or removing a file updates that reference in the same
  change.

### FAIR research software

Every NL-BIOMERO repository meets a FAIR baseline, following the
[FAIR toolbox framework](https://fair-toolbox.github.io/framework/):

- a licence that GitHub detects;
- `CITATION.cff` and `codemeta.json`;
- a README with the BIOMERO 2.0 banner of its type (see
  [Documentation](#documentation)), a "How to cite" section and a
  [repostatus.org](https://www.repostatus.org/) badge;
- tagged releases archived on Zenodo;
- CI tests that must pass before anything is published;
- `CONTRIBUTING.md` and `AGENTS.md`;
- an entry on the Research Software Directory and bio.tools where it fits.

A new repository starts with all of it. When you work in an existing
repository and notice a gap, fix it in a separate small pull request or file
an issue, as the boy scout rule in the [principles](#principles) asks.

### Finish what you release

Code added since the last stable release must meet these rules before the next
stable release ships; fix review findings before that release instead of
deferring them to a quick patch release. A stable release should mean that its
new features can be relied on.

## Releases and versions

Maintainers publish GitHub releases. Python packages derive their version from
the release tag, so do not write version numbers in source files. Releases pin
the component versions they ship with, so every build is reproducible.

## Licence of contributions

By contributing you agree that your contribution is licensed under the
licence of the repository you contribute to, and you confirm you have the
right to submit it, including any rights of your employer. There is no
contributor licence agreement. Contributions to upstream OME repositories
follow OME's own rules, including its CLA.

| Repository | Purpose | Licence |
| --- | --- | --- |
| NL-BIOMERO | Docker Compose demonstration stack and images | BSD 2-Clause |
| biomero | Python library connecting OMERO and Slurm (analyzer) | Apache-2.0 |
| biomero-scripts | OMERO scripts used with BIOMERO | GPL-2.0 |
| OMERO.biomero | OMERO.web plugin for uploads and workflows | AGPL-3.0 |
| BIOMERO.importer | Automatic import of datasets | GPL-2.0 |
| BIOMERO.shallower | OME-Zarr normalization library and container | Apache-2.0 |
| biomero-schema | Specification for BIOMERO workflows | Apache-2.0 |
| BIOMERO.ZarrViewer | OME-Zarr viewer extension | AGPL-3.0 |
| OMERO.forms | OMERO.web extension for metadata input and provenance | AGPL-3.0 |
| NL-BIOMERO-Local-Slurm | Local Slurm cluster for the demo | MIT |
| biomero-converter | Converts images to OME-TIFF and OME-Zarr | Apache-2.0 |

## Credit

Contributors are credited in the git history and release notes; the software
is cited via `CITATION.cff` and Zenodo. Papers about NL-BIOMERO are
coordinated by NL-BioImaging, the consortium behind this organisation.
Authorship is decided per paper following common scientific criteria
([ICMJE](https://www.icmje.org/recommendations/browse/roles-and-responsibilities/defining-the-role-of-authors-and-contributors.html)):
a merged pull request alone does not make you an author, but substantial
contributors are approached. AI tools are never authors.

## Code of conduct

We follow the Contributor Covenant 3.0; see
[CODE_OF_CONDUCT.md](https://github.com/NL-BioImaging/.github/blob/main/CODE_OF_CONDUCT.md)
(organisation-wide, in NL-BioImaging/.github). Report security problems
privately as described in
[SECURITY.md](https://github.com/NL-BioImaging/.github/blob/main/SECURITY.md).
