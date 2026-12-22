---
type: Reference
title: "Operations — ingest, generate, refresh, query, and lint an LLM wiki"
description: "Operational procedures for the llm-wiki skill across raw-source consolidation and codebase profiles: ingest/generate, drift-aware refresh, query with trust reports, full lint checklist, optional OKF validation, and failure mitigations."
categories: [References]
tags: [llm-wiki, operations, ingest, generate, refresh, query, lint, okf]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-19T18:48:00Z" }
---

# Operations

Shared procedures and checks behind the `llm-wiki` skill. Use [schema.md](schema.md) for common OKF/OpenWiki/Obsidian conventions, [raw-sources.md](raw-sources.md) for raw-source layout/vocabulary/templates, and [codebase.md](codebase.md) for codebase layout/vocabulary/extraction/templates.

# 1. Session checklist

1. Read the target repo's `AGENTS.md`/schema, root `Wiki/index.md` (if present), and the tail of `Wiki/log.md`.
2. Choose the profile (raw-source or codebase), confirm bundle root, source scope, and source snapshot/inventory.
3. Never edit the source layer: raw clippings or code/tests/configs/migrations.
4. Before finishing: run lint, confirm source layer untouched, and report honestly.

# 2. Init / generate a new bundle

1. **Confirm profile and bundle root.** An existing `index.md` with frontmatter marks an existing bundle root; default to `Wiki/` for a new one. If an `AGENTS.md` exists, read it and merge the profile schema rather than overwrite it.
2. **Snapshot/inventory sources.**
   - Raw profile: list raw files in `Raw/Clippings/` (or configured `Raw/`), confirm they are untouched, note original URLs and out-of-scope items.
   - Codebase profile: record git commit SHA (`git rev-parse HEAD`) or an RFC 3339 snapshot time; note `git status`; inventory languages, build manifests, source roots, entry points, tests, schemas/migrations, jobs/events, configs, docs/ADRs.
3. **Extract content.**
   - Raw profile: ingest one source at a time (or controlled batch) → write `sources/<slug>.md`, integrate into `concepts/`, `entities/`, `synthesis/`. See [raw-sources.md](raw-sources.md).
   - Codebase profile: map modules/domains, walk primary flows, extract atomic business rules with enforcement/test evidence and confidence, then modules, entities, processes, contracts, integrations, decisions, references. See [codebase.md](codebase.md).
4. **Plan the tree.** One concept per file, closed type vocabulary, one category per page, kebab-case slugs. If more than 10 files, show the planned tree/counts first.
5. **Write pages** using the profile templates. Frontmatter first, then body; cite specific claims with footnotes keyed to `sources[].id`; link related pages; use Mermaid for flows/maps.
6. **Create/merge schema.** Write conventions into target `AGENTS.md` using the template in [raw-sources.md](raw-sources.md) or [codebase.md](codebase.md), preserving existing instructions. Optionally create `METHOD.md` recording generation snapshot and checks.
7. **Write special files.** Root `Wiki/index.md` (`okf_version: "0.3"`, `title`, routing `description`, optional `license`), `Wiki/overview.md`, per-directory `index.md` files, and `Wiki/log.md` (`**Init**`, plus `**Ingest**` for raw or `**Codebase Scan**`/`**Generate**` for codebase; newest first). Every non-reserved page appears exactly once in its directory index.
8. **Validate** with §5, then report files changed, counts, draft/inferred/ambiguous/deprecated pages, gaps, snapshot, validation results, and human-review asks.

# 3. Refresh an existing wiki

## Raw-source profile

1. Read root `index.md`, directory indexes, `log.md`, and schema. Confirm raw inventory is unchanged except for new sources explicitly provided.
2. Read the new raw source without editing it; extract metadata/claims/evidence/caveats/entities/concepts/URL; write `Wiki/sources/<slug>.md`.
3. Reconcile with existing knowledge: update affected concepts/entities/synthesis, add cross-links, record contradictions/version drift explicitly, preserve human text and unknown keys.
4. Handle stale/retired knowledge: list pages past `stale_after` for review; for deprecated pages add `superseded_by` when a replacement exists; do not rewrite raw sources.
5. Update directory indexes, root index if needed, and append `**Ingest**` / `**Update**` / `**Deprecation**` entries to `log.md`; lint and report.

## Codebase profile

1. Read root `index.md`, directory indexes, `log.md`, schema, and each page's `x-codebase-commit` / `x-codebase-snapshot` and evidence paths.
2. Compute changed evidence:
   - With git: `git diff --name-only <recorded-commit>..HEAD` (plus `git status` for uncommitted changes); map changed source/test/schema/config/doc paths to pages whose `sources[]` evidence paths overlap.
   - Without git: inspect referenced evidence files and modified times/hashes; flag pages whose evidence cannot be verified for review.
3. Re-read changed evidence; determine whether behavior changed or only refactoring/formatting moved. Update conditions, outcomes, calculations, tests, links, and evidence line ranges as needed.
4. Update meaningfully: update `generated.at` only for meaning changes; bump `x-codebase-commit` on re-read pages; keep `verified` history and unknown keys/human text; if code contradicts a human-written statement, record the contradiction and flag ambiguity rather than silently deleting; tell the user when meaning changes require re-verification.
5. Handle moves/removals: create new path, preserve `generated`/`verified`, leave short `status: deprecated` stub with `superseded_by: /new/path.md` at old path; retired concepts stay with `status: deprecated` and reason.
6. Update indexes/root index and `log.md` (`**Update**` / `**Deprecation**`); lint and report.

# 4. Query contract (both profiles)

1. **Find bundle root.** Read root `index.md` frontmatter (`okf_version`, `title`, routing `description`). If not `0.3`, use best-effort v0.2 fallbacks (relative paths/files still work; tolerate missing optional fields).
2. **Navigate progressively.** Read root `index.md`, then only relevant directory `index.md` files, then needed concept pages and their cited evidence. Do not load the whole bundle.
3. **Check trust/status/freshness** for every concept used:
   - Trust tier from current verifications only: no current event → `unverified`; non-`human:` current events only → `machine-confirmed`; any current `human:` event → `human-reviewed`. If all `verified` events predate `generated.at`, say it was verified only before its last change.
   - `status`: missing = `stable`; say if `draft`; for `deprecated`, do not present as current, follow `superseded_by` (or links/body if absent) and say so.
   - Freshness: stale when `now >= stale_after` (date means 00:00 UTC; malformed = stale). Stale means "check again", not false.
   - Raw profile: label secondary/self-reported claims and caveats. Codebase profile: report `x-codebase-confidence` and `# Gaps`.
4. **Resolve conflicts** in order: current status, higher trust tier, not stale, later `generated.at`. Disclose the conflict and choice.
5. **Answer format.**
   - Answer first, grounded in the wiki and source evidence.
   - **Concepts used:** concept ID + trust tier + status + freshness.
   - **Citations:** wiki pages and evidence — raw file/URL for raw profile; code path/symbol/line and tests for codebase profile.
   - **Gaps:** parts not covered or unverified.
   Label general knowledge as general knowledge.
6. **File back valuable answers.** Add a new `Synthesis`, `Playbook`, `Concept`, or code-backed `Business Rule` page when useful; update directory/root indexes; append `**Query**` to `log.md`; lint.

# 5. Lint checklist

Run after every generate/refresh/query-filed page and periodically.

## Shared OKF v0.3 conformance

- [ ] Every non-reserved `.md` under the bundle has parseable YAML frontmatter and non-empty `type` in the selected profile's closed vocabulary.
- [ ] Root `index.md` has `okf_version: "0.3"`, `title`, routing `description`; `license` only when known; no other concept keys.
- [ ] Subdirectory `index.md` files and `log.md` have no frontmatter.
- [ ] Every content page has `title`, one-sentence `description`, exactly one allowed `categories` label, `tags` as a YAML list, `generated` with quoted RFC 3339 `at` and actor `by`.
- [ ] Unknown and `x-*` keys preserved; no duplicate keys; extension keys follow `x-<producer>-<name>` or existing bundle prefix.
- [ ] Non-concept files (`README.md`, `AGENTS.md`, `SKILL.md`) have no `type`; assets are not treated as concepts.

## Links, paths, and indexes

- [ ] Every relative markdown body link resolves to an existing file/directory; zero broken internal links.
- [ ] Body links use relative paths, no `[[wikilinks]]`; spaces percent-encoded; links not from headings/code.
- [ ] Frontmatter path fields follow v0.3 rules; bundle paths use leading `/`; profile evidence resources use their scheme/extension.
- [ ] Every non-reserved page listed exactly once in its directory `index.md`; no orphans; index descriptions match frontmatter `description`.
- [ ] Root index lists overview + each directory; directory entries use `* [Title](relative-file.md) - description`.
- [ ] `log.md` uses `# Wiki Log` and `## YYYY-MM-DD` headings newest first with bold operation bullets and recent entries.

## Raw-source profile checks

- [ ] Types limited to `Source Summary`, `Concept`, `Entity`, `Synthesis`, `Playbook`; categories limited to `Overview`, `Synthesis`, `Concepts`, `Entities`, `Sources`.
- [ ] Every `Source Summary` has original URL (or `raw://` identifier when no URL) in `resource` and `sources[].resource`, and an existing `x-wiki-raw-path` (or preserved bundle prefix) pointing to a raw file relative to the page.
- [ ] Every `Concept`/`Entity`/`Synthesis`/`Playbook` cites source summaries with leading `/sources/<slug>.md` paths and footnotes keyed to source ids.
- [ ] `Raw/` inventory untouched: compare file list and hashes/modified status before and after; no raw files renamed/moved/edited.
- [ ] Secondary/self-reported claims labeled; contradictions/version drift recorded explicitly.

## Codebase profile checks

- [ ] Types limited to `Business Rule`, `Domain Entity`, `Module`, `Process`, `API`, `Data Model`, `Integration`, `Decision`, `Synthesis`, `Playbook`, `Reference`; categories limited to `Overview`, `Synthesis`, `Business Rules`, `Codebase`, `Domain`, `References`.
- [ ] Every `Business Rule` has `# Rule`, `# Conditions`, `# Outcomes`, `# Exceptions` (or explicit "None found"), `# Enforcement`, `# Tests` (or gap), `# Gaps`, `# Related`.
- [ ] Cited code/test/schema paths exist; symbols can be located; line ranges are within file bounds at the recorded snapshot (check mechanically when possible).
- [ ] Every content page records `x-codebase-commit` or `x-codebase-snapshot`; `x-codebase-confidence: inferred|ambiguous` pages are `status: draft` and explain uncertainty.
- [ ] Rules link to modules/entities/processes/contracts where applicable; modules/processes/entities back-link implementing rules (no isolated rule pages).
- [ ] Code drift checked: evidence files changed since `x-codebase-commit` are updated or flagged; cited tests exist and match described behavior; `overview.md` coverage/counts match the bundle.
- [ ] Source tree untouched by wiki operations: `git status`/diff shows changes only under the wiki bundle, schema/method docs, and allowed logs/indexes — no source/test/config/migration edits.
- [ ] No secrets, tokens, credentials, or sensitive config values in pages; config references use key names only.

## Trust, lifecycle, and freshness (both)

- [ ] Trust tiers computed from current verifications only (`verified.at >= generated.at` or no `generated`); no fabricated `verified`; human ids only from explicit user confirmation.
- [ ] `status: draft` used for inferred/ambiguous/incomplete pages; `status: deprecated` pages state reason and have `superseded_by` (leading `/`) when a replacement exists.
- [ ] Pages past `stale_after` (or malformed values) listed for re-review; `stale_after` never guessed.
- [ ] Contradictions, version drift, and unresolved gaps flagged on pages and summarized in `overview.md`/report.

## Optional official validation

If Python 3.9+ with PyYAML is available, optionally run the official OKF skills' scripts against the bundle root:

```bash
python3 scripts/validate.py <bundle-root> --strict
python3 scripts/scan.py <bundle-root>
```

Fix errors; explain warnings (`W120` non-concept is expected only for docs such as `README.md`/`AGENTS.md`/`SKILL.md`). If scripts or PyYAML are unavailable, run the manual checklist and report honestly that the official validator was not run. Raw files and code evidence live outside the wiki bundle by design; official validators check OKF conformance of the wiki, while raw/code path checks are performed manually or by the skill's checks.

# 6. Failure-mode mitigations

| Failure | Mitigation |
| --- | --- |
| Invented URLs/facts/rules | Cite raw files/URLs or code enforcement/tests; classify confidence; mark inferred `draft`; never invent owners/SLAs/dates/line numbers. |
| Error compounding / self-reference | Immutable source layer; every page cites raw/code evidence; rebuild from sources when in doubt. |
| Stale wiki after changes | Record raw snapshots/code `x-codebase-commit`; drift checks via inventory/git diff; `stale_after` lists review candidates. |
| Type drift | Closed type vocabulary per profile in schema; lint rejects unknown types. |
| Broken links / orphans | Lint resolves every relative link; every page listed once in directory index; check Related sections. |
| Overwriting human maintenance | Preserve unknown keys, `verified` history, human text; update `generated.at` only for meaning changes. |
| Editing source layer during generation | Read-only on raw/code/tests/configs/migrations; verify source layer unchanged at lint. |
| Trust fabrication | Omit `verified` by default; only real current verifications with valid actors. |
| Secrets leakage | Reference config key names only; lint checks for sensitive values. |
| Mega-pages | One atomic concept/rule per page; split unrelated content; link instead of duplicating. |
| Contradictions silenced | Record conflicts explicitly on page and overview; choose source/code behavior as evidence, ask human for intent. |
| Scale cost | Progressive directory indexes up to ~100 pages; add search (qmd/Knowledge Compiler) beyond that and record in schema. |

# 7. Scale and maintenance

| Wiki size | Discovery mechanism |
| --- | --- |
| Under ~100 pages | Root + per-directory `index.md` suffice; no vector DB. |
| Hundreds of pages | Keep per-directory indexes; text search over pages (agentic search) helps. |
| Thousands of pages | Add search tool (e.g. qmd or Knowledge Compiler) and record the tooling change in `AGENTS.md`; keep profile evidence keys for drift/integrity checks. |

- Schedule refreshes when raw sources or code change or at a known review cadence; `stale_after` flags pages but does not schedule anything by itself.
- For teams, assign page owners from real code/docs ownership and use real `verified` events; never invent owners or verifications.
- Keep schema (`AGENTS.md`) and skill conventions co-evolving deliberately when repository needs change.

# 8. Related references

- [Shared schema](schema.md)
- [Raw-source consolidation profile](raw-sources.md)
- [Codebase profile](codebase.md)
