---
name: nl-biomero-review
description: Independent pull request review procedure for NL-BIOMERO component repositories. Use when reviewing a PR or branch you did not write, when dispatching a reviewer before asking the user to review, or when responding to review findings as the author.
---

# NL-BIOMERO Independent Review

Every PR gets an independent review before the user is asked to review it.
The standards are the shared
[contributing guide](../../../CONTRIBUTING.md),
the [engineering rules](../nl-biomero-engineering/SKILL.md) and the component's
`<repo>-dev` skill; this skill is only the procedure. When a review exposes a
missing standard, note it in the findings and propose it as a guidance change
(see the shared engineering rules).

## Dispatching a reviewer (author)

1. Push the branch and open the PR first; the review covers what is published.
2. Give the review to an agent or session that did not write the code and does
   not share the author's working context. An orchestrator may review work its
   subagents implemented, as long as it did not write that code itself.
3. Brief the reviewer with the PR (link or diff), its description and the
   repository. Do not pass your reasoning or conclusions; the reviewer should
   reach its own.
4. If no independent reviewer is available, say so in the PR and ask the user
   whether to review it themselves or arrange a reviewer. Never review your own
   change and present it as independent.

## Reviewing (reviewer)

Read `CONTRIBUTING.md`, the shared engineering rules and the component's
`<repo>-dev` skill from the default branch, the documentation for the area the
PR changes, the approved plan on the linked story (see
[nl-biomero-preview](../nl-biomero-preview/SKILL.md)), then the diff and enough
surrounding code to judge whether the change fits. The previewer already
checked the plan's design choices (place, cross-repository impact, security
design, reuse); do not redo them. Report code that deviates from the plan,
and defects the code shows the plan missed; tell the dispatcher about the
latter as a lesson for the preview guidance, not in the review. Check, in
this order:

1. **Correctness:** wrong behavior, data loss, broken contracts between
   components, missing error handling, security problems.
2. **Admins and regular users:** for a change users can see or call,
   check it works for a regular group member as well as for an admin: what
   settings and data a non-admin receives, whether permission checks run on
   the server (not only in the browser), and what each OMERO group
   permission level allows. Tests that only run as admin do not cover this.
3. **Engineering principles** from `CONTRIBUTING.md`. Developers focus on
   functionality, so reviewers own readability and maintainability: reuse
   instead of parallel code, descriptive names, small functions built from
   named steps, no hardcoded values, comments where needed, and the
   component's reference style. Review the whole module the PR touches for
   these, not only the changed lines; fix small findings in the PR and file
   an issue for larger ones. If the code is too hard to follow to judge its
   approach, report that as blocking and ask for it to be restructured first;
   do not approve what you cannot understand.
   A brief, an agreed API or an earlier decision never exempts a change from
   the rules. When a change follows a design that conflicts with a rule,
   report the conflict as a blocking finding for the user to decide; never
   waive the rule because the change was designed that way.
   Weigh the complexity against the proven benefit. When a simpler change
   would solve the observed problem (for example a few delayed retries of a
   transient failure instead of extra machinery around another component's
   internals), suggest it as a should-fix finding. Code that rests on an
   unconfirmed root cause, or works around how a third-party tool (OME, Slurm)
   behaves inside, needs evidence that the simple version is not enough.
   Compare the PR with the plan's budget. More than about 1.5 times the
   planned source lines, or a table, setting, endpoint or thread the plan did
   not list, is a finding for the maintainer, even when the code is correct.
   Check the logging rules explicitly: a decision without a log line, or a
   step of a long operation without start and end lines, is a should-fix.
   Walk the "Code style" list of `CONTRIBUTING.md` and the language section
   as a checklist over every new and changed file, not from memory, and
   report each rule as met or not met. Open the first lines of every file the
   diff adds, tests included: a missing licence header does not show in a
   diff hunk, and a new source file without it is a should-fix.
4. **Existing style:** compare everything the PR adds (code, frontend,
   documentation, configuration, tests) with the established style of the
   repository, meaning what was there before the current release, not the
   most recent addition. Name each deviation as a finding with the existing
   example it should match (for example a docs card without the icons the
   other cards use). Where recent additions already differ, the established
   style wins; fix them in the PR when small.
   Lint findings (flake8 in CI or run locally) on lines the PR adds or
   changes are nits. On other lines of a function the PR touches, mention
   them once as a boy scout nit. Findings elsewhere in the file are not part
   of the review.
5. **Tests:** regression tests at the lowest useful layer; every changed
   behavior and flag state (enabled, false, missing, empty) covered.
   Assertions check the exact outcome (for example the log level), not one of
   several acceptable outcomes.
   The user does not review tests, so the reviewer judges them critically:
   each test must fail if the behavior it names breaks. Flag tests that only
   check that a parameter is passed through, restate the implementation,
   assert on mocks they configured themselves, or pass whatever the code does.
   Check the important cases by breaking the code in a scratch copy (change a
   constant, invert a condition, drop a call) and confirming a test fails.
   Fakes of external tools (Slurm commands, unzip, SSH) must reproduce the
   behaviour the code relies on, such as restored modification times or
   accounting lag; otherwise the test cannot tell a correct check from a
   broken one. A broken change must make a test fail, not hang (give polling
   stubs a call budget), and tests that need a dependency must fail rather
   than skip in CI when it is missing.
6. **Configuration and documentation:** feature-flag and settings rules,
   docs and guidance updated with the behavior.
   For documentation, review every page the PR touches as its reader sees it,
   not only the changed lines. Check it against the audience and "Explain a
   feature once" rules in omero-biomero-expert `references/documentation.md`.
   Internals on an admin or user page, or an explanation another page already
   gives, is a should-fix finding when the PR adds it, and an issue when it
   was already there.
   Apply the boy scout rule to every page the PR touches. Shorter and
   clearer beats complete: cut repetition and padding, and replace a long
   explanation with a diagram or screenshot where it shows the same thing
   faster. Detail that some readers need moves to the page of its audience
   (often the developer guide) and is linked; it is not deleted. A page that
   grows without getting clearer is a should-fix.
   For docs with measurements, tables or figures, check the rules in
   omero-biomero-expert `references/documentation.md` (Evidence and
   performance claims): n and dispersion stated, outcome on the Y axis,
   samples described as Plates, wells and fields, and diagrams and figures
   zoomable and readable in the
   rendered page.
   When the PR adds, moves, renames or removes a file that BIOMERO writes,
   check that the file reference (NL-BIOMERO `docs/developer/biomero-files.md`)
   changes with it; a PR in another repository names the NL-BIOMERO docs PR
   that does.
7. **Parallel PRs:** when other open PRs change the same files, merge them
   with this one (`git merge-tree`) and check the result for duplicate
   definitions or changed signatures that merge without a conflict; agree
   which PR owns the shared code and the merge order.
8. **Dependencies:** a PR that uses a feature of another component must not
   be ready for merge before that component's prerelease is published and the
   minimum version is raised in the PR. A pin the PR adds or changes uses
   the latest compatible release of that dependency.
9. **Stored data:** review every change to event classes, aggregate
   attributes, event handlers, constructors and database tables against the
   history already stored in installs. Check that event names (topics) and
   attributes are unchanged, new attributes are initialised so old histories
   replay, new parameters have defaults, a test replays a history from the
   previous release, and the PR says whether a downgrade still works. Ask
   whether the change is needed at all; prefer designs without one.
10. **Planned work:** check the open stories on the project board
   (`gh project item-list 2 --owner NL-BioImaging`, if you have access to it) and the issues of the
   touched repositories for planned work in the same area; in the public
   review cite only public issue numbers, never board details. Report a change
   that clashes with a story (for example one that removes a hook or fixes a
   format the story needs). When a tiny tweak now (a parameter, a named step,
   an extension point in an existing function) would make the story easier
   later, suggest it, but do not build the story itself or add code nothing
   uses yet; mention larger preparations in the story instead.
11. **Traceability:** the PR links its issue with `Closes` or `Refs`, or says
   why it has none.
12. **FAIR baseline (never blocking):** for a PR that creates a repository or
   prepares a release, check the
   [FAIR research software baseline](../../../CONTRIBUTING.md#fair-research-software)
   and list gaps as nits. For any other PR, report a gap as a suggested
   issue, not as a finding on the PR.

Verify each finding against the code before reporting it; drop what you
cannot substantiate. Post one comment review on the pull request (never an
approval or a request for changes: agents run under the maintainer's
account), written for the maintainer and the author, and keep it in
proportion to the change:

- Put each finding as an inline comment on its line in that review, starting
  with **Blocking**, **Should fix** or **Nit**, then what is wrong and the
  fix in one or two sentences. Add why only when it is not obvious.
- The body is one line: who reviewed (an AI agent that did not write the
  change) and the count per rank, for example "no findings" or "1 should
  fix, 2 nits (inline)". Findings without a line go below it as a short list.
- Leave out empty ranks, categories with nothing found and restated facts.
  When the maintainer needs to see what was checked to trust the result, add
  at most a few bullets inside a collapsed `<details>` block.
- Put behaviour that only a real stack can confirm (UI calls, cluster
  commands, upgrades of existing data, non-admin versus admin use) in a row of
  the release test checklist on the open release PR, with this PR as its
  source. Work outside the PR's scope goes in a comment on the linked issue or
  a new issue, not in the review.

The review is public: cite planned work by its public issue number only,
never project board fields, priorities or private notes. Return the findings
to whoever dispatched you. Do not push changes to the branch.

## Responding (author)

Fix or reply to every blocking and should-fix finding; nits are optional.
Maintainer feedback can be a review, an inline review comment or a plain PR
comment (for example one mentioning an agent): read all three before deciding
there is none. A change request in any of them is a review finding; an approval
in a plain comment is approval.
Verify each suggestion against the code before applying it, as reviewers can
be wrong too.
Resolve a review comment's intent, not only the line it is attached to: apply
it everywhere in the change where the same point holds, and when that is more
than the commented line, say in the thread which places changed. GitHub moves a comment to a nearby line when its line
disappears, so a narrow fix can leave the comment pointing at code it also
meant.
One review round is the default; request a second round only when fixing a
blocking finding required non-trivial code changes.
When a rule was added or changed after a PR's last full review, the next
review checks the whole PR against the current rules, not only the delta.
When a rule changes, coordinators recheck every open PR reviewed under the
old rules before it goes to the maintainer.
Style-only findings outside a PR's own change never block or delay a
release: fix them in the same PR when that is cheap and the release happens
anyway, otherwise propose a follow-up pull request on the default branch.
To find shared names typed out as strings, compare every string literal in
the touched files against core `biomero.constants`, not only the changed
lines.
React 👍 to each finding you applied and resolve its thread; reply in the
thread only when you did not apply it or applied it differently, saying why.
React 👍 to the review itself once every finding is handled. Do not add a
summary comment. Then wait until CI passes and ask the user to review.
Test-only PRs (for
example into the biomero-scripts `test-suite` branch) are the exception: the
user does not review them, so a passing independent review is their approval
and the coordinating agent merges them once the paired production change
allows it. When a finding or
the user's review exposes a general standard, propose it as a guidance change
to `CONTRIBUTING.md` or the shared or component skill.
