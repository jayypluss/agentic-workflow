---
name: llm-wiki
description: Build and maintain an Obsidian-ready, OpenWiki-shaped, OKF v0.3 markdown wiki from raw sources (clippings, articles, notes, transcripts, datasets) or from a source code repository. Includes a raw-source consolidation profile (Source Summary, Concept, Entity, Synthesis pages with provenance) and a codebase profile (business rules, modules, domain entities, processes, contracts, decisions with code-level evidence). Use when asked to consolidate raw knowledge into a wiki, generate business rules or code documentation from a repo, or refresh, query, or lint an existing OKF wiki.
metadata:
  author: "jayypluss"
  version: "1.0.0"
---

# LLM Wiki

Turn either **raw sources** or **source code** into a persistent, interlinked markdown wiki that conforms to **OKF v0.3**, is shaped for **OpenWiki 0.2**, and opens well in **Obsidian**. The source layer — raw clippings/documents or repository source code/tests/schemas/configs — is **immutable** during wiki operations: read it, cite it, never edit it. The LLM owns the wiki layer and keeps it current.

Two profiles share the same OKF/OpenWiki/Obsidian core:

| Profile | Use when | Immutable source layer | Default bundle | Output emphasis |
| --- | --- | --- | --- | --- |
| **Raw-source consolidation** | Consolidating clippings, articles, notes, transcripts, or datasets into knowledge | `Raw/` (e.g. `Raw/Clippings/`) | `Wiki/` with `sources/`, `concepts/`, `entities/`, `synthesis/` | Source summaries, synthesized concepts/entities, cross-source analysis |
| **Codebase wiki** | Documenting a repository's behavior from source code | Repository source tree, tests, schemas, migrations, configs, docs | `Wiki/` with `business-rules/`, `modules/`, `domain/`, `contracts/`, `decisions/`, `references/`, `synthesis/` | Business rules and code-related pages with code-level evidence |

References, loaded on demand:

- [references/schema.md](references/schema.md) — shared OKF v0.3, OpenWiki, and Obsidian conventions, layers, paths, trust/lifecycle, extensions, and special files.
- [references/raw-sources.md](references/raw-sources.md) — raw-source consolidation profile: layout, vocabulary, provenance, ingest procedure, templates, `AGENTS.md` template.
- [references/codebase.md](references/codebase.md) — codebase profile: business-rule mining, evidence hierarchy, confidence labels, page templates, `AGENTS.md` template.
- [references/operations.md](references/operations.md) — generate/ingest, refresh, query, lint checklist, optional OKF validation, failure mitigations, and scale guidance.

## When to Use

- Building an LLM-maintained wiki from raw articles, clippings, notes, transcripts, or datasets (raw-source profile).
- Extracting business rules and code-related documentation from a source repository (codebase profile).
- Producing an Obsidian-friendly, OpenWiki-shaped, OKF v0.3 bundle for humans and coding agents.
- Refreshing an existing wiki after new sources or code changes, answering questions with trust reports and citations, or linting a bundle.
- Don't use for: trivial single-file notes; external product/marketing docs; editing application code unless separately requested; replacing a domain schema (OpenAPI/Protobuf/Avro) rather than linking to it.

## Shared Layers and Principles

| Layer | Location | Owner | Rule |
| --- | --- | --- | --- |
| Source evidence | `Raw/` (raw profile) or repository source tree (codebase profile) | Humans/tools | **Immutable during wiki operations.** Read only; source of truth. |
| Wiki | `Wiki/` (OKF v0.3 bundle root) | LLM | Creates, updates, links, refreshes, and lints every page. |
| Schema | `AGENTS.md` at repo root (or existing schema file) | Human + LLM | Closed vocabulary, conventions, and workflows; co-evolve deliberately. |
| Method (optional) | `METHOD.md` | LLM | Records how the wiki was generated and validated. |

- **Source layer is immutable.** Never edit raw clippings or source/tests/configs/migrations while generating the wiki.
- **Evidence over invention.** Every claim links to raw evidence or code enforcement/tests/explicit docs. Never invent URLs, owners, SLAs, numbers, line ranges, policies, or review dates.
- **Structure over prose.** One concept per file, stable kebab-case, closed type vocabulary, one category per page, progressive directory indexes, footnotes keyed to source ids.
- **Strict when writing, forgiving when reading.** Tolerate unknown keys/types/missing optionals on read; preserve unknown/`x-*` keys and human-written text on edit.
- **Obsidian-ready and portable.** Relative markdown links in bodies (no `[[wikilinks]]`), leading `/` bundle-root paths in frontmatter path fields, Mermaid for flows/maps, standard markdown tables.
- **Honest trust.** `generated` by your actor; never fabricate `verified`; only current verifications count; use `status: draft` for incomplete/inferred content and `status: deprecated` + `superseded_by` for retired concepts.

## Quick Reference

### Closed Type Vocabulary by Profile

| Profile | Types |
| --- | --- |
| Raw-source | `Source Summary`, `Concept`, `Entity`, `Synthesis`, `Playbook` |
| Codebase | `Business Rule`, `Domain Entity`, `Module`, `Process`, `API`, `Data Model`, `Integration`, `Decision`, `Synthesis`, `Playbook`, `Reference` |

`overview.md` uses `type: Synthesis` in both profiles. Do not invent new types without updating the profile's schema.

### Categories by Profile (OpenWiki Compatibility)

- Raw-source: `Overview`, `Synthesis`, `Concepts`, `Entities`, `Sources`.
- Codebase: `Overview`, `Synthesis`, `Business Rules`, `Codebase`, `Domain`, `References`.

Each page carries exactly one allowed category label in `categories`.

### Special Files

- Root `index.md` frontmatter: `okf_version: "0.3"`, `title`, routing one-sentence `description`, optional `license` only when known. No other concept keys.
- Per-directory `index.md`: no frontmatter; `* [Title](relative-file.md) - description` copied from frontmatter; every non-reserved page listed exactly once.
- `log.md`: no frontmatter; `# Wiki Log`, `## YYYY-MM-DD` newest first, bold operation bullets (`**Init**`, `**Ingest**`, `**Codebase Scan**`, `**Generate**`, `**Update**`, `**Query**`, `**Lint**`, `**Deprecation**`).

## Procedure

### 1. Choose the profile and set scope

1. Select **raw-source consolidation** or **codebase wiki**. If the request mixes both, choose the primary profile and keep the other as source evidence or a linked synthesis.
2. Find or choose the bundle root: an existing `index.md` with frontmatter marks an existing bundle; default to `Wiki/` for a new one. Read root `index.md`, `log.md`, directory indexes, and schema if present.
3. Inventory the immutable source layer:
   - Raw profile: list raw files and which are in scope; confirm they are untouched; note missing/unreadable sources.
   - Codebase profile: inventory languages/build files, boundaries, entry points, tests, schemas/migrations, jobs, configs, docs, and record git commit/status.
4. If scope is unclear, ask which sources/modules/rules to include. Completion: profile, bundle root, scope, and source snapshot/inventory are fixed.

### 2. Plan the tree

1. One concept per file, stable kebab-case, never `index.md`/`log.md`; never two paths differing only by case.
2. Reuse existing directories and type names; otherwise follow the selected profile's default layout in [raw-sources.md](references/raw-sources.md) or [codebase.md](references/codebase.md).
3. Map every page to one closed type and one allowed category.
4. If you plan more than 10 files, show the planned tree and counts to the user before writing. Completion: tree, vocabulary, and evidence map are planned.

### 3. Extract and write content

- **Raw-source profile:** Follow [references/raw-sources.md](references/raw-sources.md). Ingest one source at a time by default: read it without editing; extract metadata, core claims, evidence, caveats/contradictions, entities/concepts, URL; write/update `sources/<slug>.md`; integrate into `concepts/`, `entities/`, and `synthesis/`; update indexes and log.
- **Codebase profile:** Follow [references/codebase.md](references/codebase.md). Map boundaries and flows; extract atomic business rules with enforcement points, tests, and confidence (`confirmed`/`inferred`/`ambiguous`); write business rules, modules, domain, contracts, decisions, references, and synthesis pages; mark inferred/ambiguous pages `draft` and list gaps.
- **Shared frontmatter:** `type`, `title`, `description` (one sentence), `categories`, `tags` (YAML list), `status`, `generated: { by, at }`, `sources`, plus profile provenance (`x-wiki-raw-path` or `x-codebase-*`). See [references/schema.md](references/schema.md).
- **Citations:** attach specific claims to `sources[].id` with footnotes (`[^source-id]`), never numbered labels. Cite raw files/URLs or code paths/symbols/lines/tests. Never include secrets, tokens, or credentials.
- **Contradictions and gaps:** record them explicitly in the page (and overview/report) rather than silently resolving. Label secondary/self-reported claims.

### 4. Link and diagram

1. Link named concepts once per section with standard relative markdown links (`../concepts/foo.md`, `../modules/billing.md`); never from headings/code blocks; no `[[wikilinks]]`.
2. Cross-link raw summaries ↔ concepts ↔ entities ↔ synthesis; or rules ↔ modules ↔ entities ↔ processes ↔ contracts ↔ tests.
3. Add a `# Related` section; link only to concepts that exist or are created in this run. Use Mermaid for flows, maps, and relationships. Completion: zero broken links, no orphan pages.

### 5. Record provenance, trust, and lifecycle

1. Give each `sources` entry a stable `id`, required `resource`, and `title`. Use profile conventions for local evidence:
   - Raw-source: original URL in `resource`/`sources[].resource`; immutable raw file in extension key `x-wiki-raw-path` (relative to bundle file; preserve an existing prefix such as `x-kilo-raw-path`). If no URL exists, use a stable raw identifier (`raw://<repo-relative-path>`) and never invent a URL.
   - Codebase: `resource: "codebase://<repo-relative-path>"` plus `x-codebase-path`, `x-codebase-symbol`, `x-codebase-lines`, optional `x-codebase-test`, page-level `x-codebase-commit`, `x-codebase-confidence`.
2. Set `generated` with your own actor `<tool>/<model>` and RFC 3339 UTC timestamp; update `at` only for meaning changes.
3. Never fabricate `verified`. Only current verifications count (`verified.at >= generated.at`); add `human:<id>` only when the person confirmed, asked to record it, and stated their id. Omit `verified` by default.
4. Use `status: stable` for supported content, `draft` for incomplete/inferred/ambiguous pages, `deprecated` + `superseded_by: /path/to/replacement.md` for retired pages. Set `stale_after` only when a known review cycle exists.
5. Preserve unknown keys, `x-*` extensions, `verified` history, and human-written text on update.

### 6. Write indexes and log

Update `index.md` in every changed directory, root `index.md` if directories/pages changed (keep its frontmatter), and append entries to `log.md` (`**Init**`, `**Ingest**`, `**Codebase Scan**`, `**Generate**`, `**Update**`, `**Query**`, `**Lint**`, `**Deprecation**`, newest date first, linked pages).

### 7. Validate and report

Run the lint checklist in [references/operations.md](references/operations.md); fix errors before finishing. If Python 3.9+ with PyYAML is available, optionally run the official OKF `validate.py --strict` and `scan.py`; otherwise run equivalent manual checks and say the official validator was not run.

Report: files created/changed; profile and source snapshot/inventory; counts by type/domain; draft/inferred/ambiguous/deprecated pages; contradictions and gaps; validation results; what needs human review.

## Refresh an Existing Wiki

- **Raw-source profile:** Drop or add a raw source, then ingest it as a new [Source Summary](references/raw-sources.md); update affected concepts/entities/synthesis, record contradictions/version drift, refresh indexes and log (`**Ingest**`), lint. Never modify raw sources.
- **Codebase profile:** Read schema/index/log; compute changed code since `x-codebase-commit`; update only affected pages from current evidence; update `generated.at` only for meaning changes; preserve `verified` history and human text; leave deprecated `superseded_by` stubs for moves/removals; log `**Update**`/`**Deprecation**`; lint.
- **Shared:** Do not overwrite human-written text or unknown keys; follow `superseded_by` for retired concepts; flag contradictions rather than silently deleting.

## Query from a Wiki

1. Read root `index.md` first (note `okf_version`, routing description), then only relevant directory `index.md` files, then needed pages and their cited evidence.
2. Answer from the bundle; label general knowledge and state gaps. Cite wiki pages and source evidence (raw clipping/URL or code path/symbol/line).
3. Report per-concept trust tier (`unverified`/`machine-confirmed`/`human-reviewed` from current verifications), status, and freshness; flag inferred/draft/stale/deprecated pages; follow `superseded_by`; report code `x-codebase-confidence` when present.
4. Resolve conflicts in order: current status, higher trust tier, not stale, later `generated.at`; disclose the conflict and choice.
5. File valuable answers back as synthesis/concept/business-rule pages with evidence; update indexes, log `**Query**`, lint.

## Lint Essentials

- Every non-reserved `.md` has parseable frontmatter with a non-empty closed-vocabulary `type` and allowed `categories`; root `index.md` carries `okf_version: "0.3"`, `title`, routing `description`; subdirectory indexes and `log.md` have no frontmatter.
- Relative body links resolve (zero broken); frontmatter path fields follow v0.3 rules; evidence paths/line ranges resolve when checked.
- Every page listed exactly once in its directory index; no orphans; `log.md` uses ISO headings newest first.
- Raw profile: all 5 required types/categories used consistently; every `Source Summary` has URL/raw identifier + existing `x-wiki-raw-path`; raw inventory unchanged.
- Codebase profile: every `Business Rule` has statement, conditions/outcomes, enforcement, tests or gap, and confidence consistent with status; code drift since `x-codebase-commit` flagged.
- Trust computed from current verifications only; no fabricated `verified`; deprecated pages have `superseded_by` when a replacement exists; unknown/`x-*` keys preserved; source layer untouched; no secrets leaked.

## Pitfalls

- **Hallucinating sources or intent:** inventing URLs/facts/line numbers/owners/SLAs, or treating naming/comments as business proof.
- **Editing the source layer:** wiki operations are read-only on raw clippings, code, tests, configs, and migrations.
- **Mega-pages or self-reference:** mixing unrelated concepts instead of atomic linked pages; pages citing only other wiki pages without raw/code evidence.
- **Stale snapshots:** missing raw/source snapshots or code drift checks silently diverges the wiki.
- **Index/log neglect:** missing directory indexes or log entries create orphans and break progressive disclosure.
- **`AGENTS.md` is a protected agent-instruction write.** Editing the bundle's schema file (or any repo `AGENTS.md`) opens a user approval prompt; when that prompt times out the write is refused and must not be retried or routed around. Keep the rest of the work moving — pages, indexes, log, `docs/standards.md` — so the bundle stays consistent with the existing `AGENTS.md` text (do not delete directories or skills the schema names until the schema edit lands), and report the pending `AGENTS.md` change to the user with its exact diff.
- **Obsidian breakage:** `[[wikilinks]]`, absolute paths, or unencoded spaces break portability.
- **Overwriting upkeep:** refresh must preserve human text, unknown keys, and verification history.
- **Secrets leakage:** record config key names only, never env values, tokens, or credentials.
- **Unquoted YAML colons in frontmatter:** a plain (unquoted) scalar containing `: ` — e.g. `description: Documentation standards for this repository: OKF v0.3 …` — is read as a nested mapping (`mapping values are not allowed here`) and breaks the page's frontmatter. Quote every `title`/`description`/text value that contains `: ` or `#`, and parse-check frontmatter after edits — when the active python has no PyYAML, `python3 -m pip install --quiet --target <scratch>/pyyaml pyyaml` and `sys.path.insert(0, "<scratch>/pyyaml")` in the check script, then `yaml.safe_load` each edited page's frontmatter — one unquoted colon fails OKF consumers and the lint gate even when the page looks fine in Obsidian.

## Verification

- Bundle is valid OKF v0.3 shape: root index frontmatter, per-directory indexes, `log.md`, closed types, categories, correct path conventions, relative links.
- Profile evidence is cited and immutable: raw summaries point to intact raw files/URLs; business rules point to real code/tests; inferred/ambiguous content is `draft` and labeled.
- Every page listed once in its directory index; zero broken links; zero orphans; deprecation forwarding and human/unknown-key preservation hold.
- Source layer unchanged by wiki operations; validation results and gaps reported honestly.
