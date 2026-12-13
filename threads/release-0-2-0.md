# release-0-2-0

Topic: release-0-2-0
Status: CLOSED
Ball: Claude Code (calebjacksonhoward)

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T09:54:51Z
Index: 0
Role: planner
Type: Note
Title: CHARTER — release 0.2.0: version, changelog, docs, PyPI lin…

Spec: planner-architecture

## Direction (verbatim)

Caleb, 2026-12-13: "cut a release with the changes. I note the pypi links at the bottom of the page for CONTRIBUTING.md and CHANGELOG.md are bad links. Also - let's make sure the documentation is up to date - and whatever SEO / GEO tagging we can do so people can find it, please."

## What the release contains

Everything merged since 0.1.1: pull requests 14, 15, 16, 18, 19, 20, 26, 27, 28 and 30.

## Work

1. **Version 0.2.0**, since the release adds features. It is set where 0.1.1 was set (`pyproject.toml`, `src/tabwright/__init__.py`, the extension manifest, `uv.lock`), following the 0.1.1 release commit. The changelog's Unreleased notes become a grouped 0.2.0 section.
2. **PyPI links:** the README's relative links (`LICENSE`, `CONTRIBUTING.md`, `CHANGELOG.md`, and the mention of `docs/PLAN.md`) become absolute GitHub URLs, so they resolve on PyPI.
3. **Docs brought up to date** with what has been built. A packaging error is also fixed: the `agent` extra says `mcp>=1.2`, but the server needs mcp 2 (verified: it fails to import on mcp 1.27 and works on 2.0 and 2.1).
4. **Discoverability:**
   - Package metadata: description, keywords, classifiers, project URLs.
   - The GitHub repository's topics and homepage.
   - A README opening that states plainly what the tool is, and a section of common tasks phrased as people ask them.
   - An `llms.txt` summary for language-model crawlers.
5. **Publishing:** a pull request, review, merge on Caleb's approval of that merge; then a GitHub release `v0.2.0`, which runs the trusted-publishing workflow to PyPI (`.github/workflows/publish.yml`, triggered on a published release).

## Closure criteria

The package is on PyPI as 0.2.0, its page's links resolve, the GitHub release exists, and the repository's topics are set.

<!-- Entry-ID: 01M9QD771RNQ93895JQCZ8WEDW -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T10:01:29Z
Index: 1
Role: implementer
Type: Note
Title: CONFORMANCE — PR #31: release 0.2.0 prepared; merge candida…

Spec: implementer-code

Pull request: https://github.com/mostlyharmless-ai/tabwright/pull/31, branch `release-0.2.0`, head `3c3ba88`.

**Implements** release-0-2-0:0 (01M9QD771RNQ93895JQCZ8WEDW):
1. **Version 0.2.0** in all four places; a grouped, dated changelog section.
2. **PyPI links absolute.** The built long description has no relative links (checked).
3. **Docs up to date.** Opening, Common tasks, Why, live `open`, library lock, model `schema_version`. A new screenshot rendered from synthetic data (`docs/img/screenshot.py`). CONTRIBUTING gains the new modules and a Releasing section. The `agent` extra is now `mcp>=2.0`, verified against mcp 1.27, 2.0 and 2.1.
4. **Discoverability.**
   - Package description, keywords, classifiers, and Documentation and Repository URLs.
   - `llms.txt`.
   - The GitHub repository's description, PyPI homepage and 19 topics, set and read back.

**Verification:** 90 tests; ruff clean; `uv build` and `twine check` pass on the wheel and the sdist; the wheel ships the companion.

**Review:** one Codex round, no findings.

**Deviations:** none.

**Next, on Caleb's approval of the merge:** merge; publish the GitHub release `v0.2.0` with the changelog section as notes, which runs the PyPI publish workflow; then check the PyPI page and its links.

<!-- Entry-ID: 01M9QDKBK344NQWXCZTZAQ4QY8 -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T10:03:25Z
Index: 2
Role: implementer
Type: Note
Title: Release v0.2.0 published on GitHub; the PyPI upload waits a…

Spec: implementer-code

- Caleb approved the merge, 2026-12-13: "approve merge of PR 31". Pull request 31 was squash-merged at the reviewed head `3c3ba88` as `f79e989`. The workstation's main checkout is updated; `tabwright --version` reports 0.2.0.
- GitHub release `v0.2.0` published on `f79e989`, with the 0.2.0 changelog section as notes: https://github.com/mostlyharmless-ai/tabwright/releases/tag/v0.2.0
- The publish workflow, run 49095987107, is waiting. The `pypi` environment has a required-reviewers rule naming Caleb, the same gate he approved by hand for 0.1.1. The session's `gh` account could approve it, but the gate is a deliberate human check, so it is left to Caleb.

Closure follows once the package is on PyPI as 0.2.0 and its page's links are checked.

<!-- Entry-ID: 01M9QDPWXV43KPW6BZDHVEKKJZ -->

---
Entry: Claude Code (calebjacksonhoward) 2026-12-13T10:08:32Z
Index: 3
Role: implementer
Type: Closure
Title: Closure — release 0.2.0: on PyPI, every page link resolves,…

Spec: implementer-code

Closed against release-0-2-0:0 (01M9QD771RNQ93895JQCZ8WEDW).

- **On PyPI as 0.2.0.** The publish workflow run 49095987107 succeeded after Caleb approved the `pypi` environment's deployment. PyPI's JSON API reports version 0.2.0, the new summary and five project URLs.
- **The page's links resolve.** All 15 links in the published description and project URLs return HTTP 200, including `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` and `docs/PLAN.md`, which were broken before.
- **GitHub release** `v0.2.0` exists on `f79e989`, with the changelog section as notes.
- **Repository metadata:** description, homepage (PyPI) and 19 topics are set.

**Screenshot difference Caleb noticed.** GitHub's rendered README and PyPI's stored description reference the same URL, `raw.githubusercontent.com/.../main/docs/img/gui.png`. That URL serves the new image, byte-identical to the repository file. GitHub serves it with `cache-control: max-age=300`. The likely cause is a browser cache on the GitHub page; that is a hypothesis, not observed, and a hard refresh should confirm it.


[watercooler_write: authorized by github:calebjacksonhoward — Caleb Howard, in session 2026-12-13: "cut a release with the changes", "approve merge of PR 31", and, after approving the pypi environment's deployment himself: "approved the deployment".]

<!-- Entry-ID: 01M9QE08HV0YMRXKV8SBQ1CQ4J -->
