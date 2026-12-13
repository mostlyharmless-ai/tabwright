# release-0-2-0

Topic: release-0-2-0
Status: OPEN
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
