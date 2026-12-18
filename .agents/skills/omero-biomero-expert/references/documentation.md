# NL-BIOMERO documentation rules

## Audience determines content and navigation

| Category | Reader | What belongs here |
| --- | --- | --- |
| User Guide | Biologists and researchers operating the UI | Which screen to open, what to select, how to run an analysis and interpret its visible results. Not storage formats or implementation details. |
| System Administration | OMERO administrators/managers deciding what to enable, and IT staff configuring it | Purpose, benefits/costs, prerequisites, feature flags, configuration and operational consequences. Do not assume they want to write code or understand the internals. |
| Developer Guide | Coding image analysts and BIOMERO developers | How the feature works: data representations, identity checks, reconstruction, scientific semantics, APIs and useful code examples. |

"User-facing" means documentation for people using the software rather than
an internal development diary. It does not automatically mean **User Guide**.
Image analysts who work with code belong to the developer audience, even when
they do not develop BIOMERO itself. Concise writing can still be technical.

Leave every page you touch shorter and clearer than you found it (the boy
scout rule for docs): cut repetition and padding, and use a diagram or
screenshot where it shows the same thing faster than paragraphs. Detail that
some readers need moves to the page of its audience (often the developer
guide) and is linked; it is not deleted. A page that grows without getting
clearer is not done.

Keep normal behavior, usage and configuration separate from version-to-version
upgrade instructions. Deployment prerequisites belong in setup/admin guides;
migration steps belong in dedicated upgrade documentation, and release-specific
changes belong in release notes. PR dependencies, release coordination and
validation plans belong in PRs or maintainer records. For an unreleased feature,
describe the intended product behavior without inventing an upgrade narrative.
A bug fix does not automatically warrant a compatibility section in a general
guide; document changed behavior only where it helps that guide's reader.

## Explain a feature once

- Detailed OMERO.biomero administrator controls belong in the dedicated
  NL-BIOMERO admin guide. Component READMEs provide an overview and link to that
  guide; avoid adding isolated option manuals to scripts or library READMEs.
- Lead with what the feature does and why it is useful. Let measured benefits
  speak for themselves; avoid hype or universal performance promises.
- Use descriptive titles, like "Shallow OME-Zarr Storage" or "Detached BIOMERO
  Workflows", not "Optional ...". Explain enablement in the page, not its title.
- Keep the admin overview short: a small benefits/costs table, configuration,
  and operational limits. Link to the developer explanation for internals.
- When you add to a page, reread the whole page. For each paragraph, ask what
  this page's reader does differently after reading it; move what only
  explains how the feature works to the developer page, and cut what no one
  acts on. A change may remove as much as it adds.
- Every fact has one home page; other pages link to it. Before explaining
  something, search the docs for where it is already explained. An admin page
  longer than its developer page usually explains internals.
- State a limitation together with what still works and what the reader can
  do about it, as precisely as it applies (which tool, which access path); a
  bare "cost" reads as a reason to skip the feature. Name the versions a step
  applies to instead of "older data" or "existing installations".
- Start feature pages with purpose and practical enablement, including the
  supplied demo's defaults, then a short "Summary for system administrators" note before
  detailed setup. Write as documentation for the released feature, not the
  branch or validation campaign that produced it. Use a version notice only
  when a stable-version compatibility boundary is essential to the reader.
  Reflect the actual control: deployment flag, admin setting or per-run action;
  do not invent a flag to make pages look uniform.
  Core setup pages such as Slurm integration can use the same practical note
  without being described as optional features.
- On the developer page, go deeper without repeating the admin overview or
  explaining the same lifecycle in several different forms. Prefer one useful
  Mermaid diagram over repeated prose when relationships are hard to follow.
- Keep prerequisites and compatibility limits explicit. Explain which features
  the demo enables and how custom deployments configure them. Check actual
  gating behaviour: remote shallowing defaults on only within enabled shallow
  storage; it does nothing without the main shallow flag.
- Test plans, site-specific smoke instructions, implementation history,
  workflow UUID inventories and deployment audits are not product
  documentation. Do not name internal environments, feature branches, pull
  requests or prerelease builds in public feature prose. Keep code examples
  when they help the intended reader perform a supported task.

## Evidence and performance claims

Public docs need a short, contextual summary, not the experimental ledger.
Distinguish stored bytes, transferred archive bytes, elapsed time, consumed CPU,
allocated HPC resources and monetary cost. State material comparison limits;
do not turn smoke timings into controlled speedup claims or extrapolate large
Plate performance linearly from image count alone.

Report measurements with the rigour of a paper:
- Every table and figure states n per condition. When n > 1, give the
  dispersion (mean with SD or a 95% confidence interval, and say which); mark
  n = 1 as a single run without an interval. Never leave a reader guessing
  whether a number is one run or an average.
- Figures put the measured outcome (time, size) on the Y axis and the
  categories or conditions (Plate, configuration, stage) on the X axis, with
  units on the axis.
  Draw the dispersion on the bar or point it belongs to (an error bar centred
  on its bar, individual values overlaid on it), never as a separate element
  beside it: on a categorical axis that reads as another category.
- Describe samples the way biologists know them: Plate format and wells used,
  fields per well, channels, Z and T, and not only the total image count.
- Every diagram and figure must be zoomable in the rendered page. Mermaid
  diagrams get scroll-to-zoom and drag-to-pan from `mermaid_d3_zoom = True` in
  `docs/conf.py`; keep it on. Figures (SVG, PNG) link to their full-size file
  so the browser can zoom them. Check them in a browser; if one is still not
  readable when zoomed, split it into smaller diagrams.

Preserve detailed measurements outside the published docs before removing them,
in the maintainers' private evidence store (ask for its location); private,
environment-specific raw artifacts remain there. Keep
original reports and structured measurements with provenance and unknown
fields, rather than inventing values. Do not publish host-specific/private
operational details with a public summary.

## Navigation and preview

Use existing audience categories in `docs/_navigation.rst`. Do not add a separate
top-level toctree in `docs/index.rst` for one optional feature. Folder names do
not determine sidebar grouping. Preserve existing URLs and cross-references
when rewriting a page unless a move is needed and its links are updated.
Order admin navigation from deployment and prerequisites to dependent features,
then optional extensions and maintenance. The core sequence is demo setup, full
deployment, analyzer/Slurm, importer administration, analyzer/importer
integration, and features that depend on that combined path such as shallow
storage. Keep it flat and group maintenance actions such as metadata refresh
with Backup & Restore through page order, not new categories. Keep the admin
index consistent with it. Use consistent title case while preserving official
product names such as BIOMERO.analyzer, BIOMERO.importer, OMERO.biomero and
OME-Zarr.

Use the local Sphinx procedure in `SKILL.md`, not a multiversion build. After
navigation changes, use `-E -a` so previously unchanged pages get the new sidebar.
Verify the user's exact generated page and report the build path. Check warnings
for touched pages and distinguish unrelated warnings from new problems. Opening
an old worktree's HTML or blaming browser cache is not a substitute for checking
the generated HTML itself.
