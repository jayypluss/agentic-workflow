---
type: Reference
title: "Wiki schema — OKF v0.3 / OpenWiki 0.2 / Obsidian (shared)"
description: "Shared conventions for LLM wikis built from raw sources or source code: layers, OKF v0.3 frontmatter, paths, trust/lifecycle, extensions, Obsidian/OpenWiki shape, and special files; profile guides add vocabulary and provenance."
categories: [References]
tags: [llm-wiki, okf, openwiki, obsidian, schema]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-19T18:48:00Z" }
---

# Shared wiki schema

This reference is the common contract for both `llm-wiki` profiles: [raw-source consolidation](raw-sources.md) and [codebase wiki](codebase.md). Each profile reference defines its own bundle layout, closed type/category vocabulary, provenance keys, extraction procedure, page templates, and copyable `AGENTS.md` template. [operations.md](operations.md) covers generate/ingest, refresh, query, lint, and validation.

# 1. Layers and ownership

| Layer | Location | Owner | Rule |
| --- | --- | --- | --- |
| Source layer | `Raw/` (raw profile) or repository source tree (codebase profile) | Humans/tools | **Immutable during wiki operations.** Read only; source of truth. |
| Wiki | `Wiki/` (or existing bundle root) | LLM | Creates, updates, links, refreshes, and lints every page. |
| Schema | `AGENTS.md` at repo root or existing schema file | Human + LLM | Closed vocabulary, conventions, workflows; co-evolve deliberately. |
| Method (optional) | `METHOD.md` | LLM | Records how the wiki was instantiated and validated. |

Never edit the source layer to make the wiki "fit". If a target repo already has `AGENTS.md`, preserve its content and merge the selected profile's schema section into it.

# 2. Bundle conventions

- **Bundle root** is marked by a root `index.md` with YAML frontmatter (`okf_version: "0.3"`, `title`, routing `description`, optional `license` only when known). No other concept keys in root frontmatter.
- **Reserved filenames** at every level: `index.md` (directory catalog) and `log.md` (update timeline). Never use them for concept pages.
- **Concepts**: one UTF-8 markdown file per concept with parseable YAML frontmatter and a non-empty `type` from the selected profile's closed vocabulary. Files without `type` (`README.md`, `AGENTS.md`, `SKILL.md`) are non-concept files skipped by OKF consumers; non-markdown files are assets.
- **Directories**: stable kebab-case file names; never two paths differing only by case; every directory under the bundle has its own `index.md` (OpenWiki 0.2 / OKF §8 progressive disclosure).
- **Reuse on refresh**: keep existing directory names and type names; do not create alternate spellings. Add new types only after updating the profile schema and `AGENTS.md`.

# 3. OKF v0.3 frontmatter

Example (core fields; profile references add provenance keys):

```yaml
---
type: Concept
title: "Human-readable title"
description: "One-sentence summary used by the directory index."
categories: [Concepts]                 # exactly one allowed label for the profile
tags: [okf, llm-wiki]                  # YAML list; a scalar is a single tag
resource: "https://example.com/source" # optional canonical URI of the underlying asset
status: stable                         # draft | stable | deprecated (omitted = stable)
generated: { by: "<tool>/<model>", at: "2026-12-19T18:48:00Z" }
stale_after: "2027-06-30T00:00:00Z"    # only when a known review/refresh cycle exists
sources:
  - id: source-id
    resource: "https://example.com/source"
    title: "Source title"
---
```

Rules:

- **Required core fields**: `type`, `title`, `description`. Write `description` as one sentence; directory indexes copy it.
- **Closed vocabulary**: `type` and `categories` come from the selected profile's tables (see [raw-sources.md](raw-sources.md) and [codebase.md](codebase.md)).
- **Quoted scalars**: quote timestamps, actors, and values that look numeric/boolean. Do not repeat keys.
- **`generated`**: `{ by: "<tool>/<model>", at: "<RFC 3339 UTC>" }`. Update `at` only for meaning changes; keep it for format/whitespace/link fixes.
- **`status`**: `stable` for supported content; `draft` for incomplete, inferred, or ambiguous pages; `deprecated` for retired pages (with `superseded_by` when a replacement exists).
- **`stale_after`**: absolute RFC 3339 instant; content is stale when `now >= stale_after` (a date without time means 00:00 UTC that day; malformed = stale). Set only when a real review cycle is known; never guess.
- **`sources`**: derivation materials with stable `id`, required `resource`, optional `title`, plus optional credibility signals (`author`, `usage_count` with `usage_window`, `last_modified`) only when real values exist. Footnoted claims use the source `id` as label (`[^source-id]`), never numbered labels.
- **`resource`**: canonical URI/identifier of the underlying asset when one exists; profile guides define code/raw evidence conventions.
- **`superseded_by`**: leading `/` bundle path to replacement; used for deprecated/moved concepts.
- **`verified`**: list of `{ by, at }` events; omit unless a real verification occurred. **v0.3 counts only current events**: `verified.at >= generated.at` (or no `generated`). Actors are `<producer>/<version>` or `human:<id>` / `team:<id>` / `process:<id>`; only `human:` earns human-reviewed. Never add a `verified` event for content generated in the same run; never infer human ids from login/git config; if a person confirmed, asked to record it, and stated their id, record it, otherwise say why no verification was recorded.
- **Trust tiers** from current verifications only: none → `unverified`; non-`human:` current events only → `machine-confirmed`; any current `human:` event → `human-reviewed`. If every event predates `generated.at`, say the page was verified only before its last change.
- **Conflict resolution when answering**: (1) current status (`stable`/`draft`), (2) higher trust tier, (3) not stale, (4) later `generated.at`. Disclose the conflict and choice.

# 4. Paths, links, and extensions

OKF v0.3 resolves body links and frontmatter path fields (`resource`, `sources[].resource`, `superseded_by`, executor/attester resources) the same way:

- value with a scheme (`https:`, `codebase:`, `raw:`) → absolute URL/identifier;
- value starting with `/` → resolves from the bundle root (`Wiki/`);
- anything else → resolves from the directory of the containing file.

Writing conventions:

- **Body links**: standard relative markdown links (`../concepts/foo.md`, `../modules/billing.md`), once per section, never from headings/code blocks, percent-encode spaces. No `[[wikilinks]]` inside the bundle; links work in Obsidian, GitHub, and OpenWiki-style viewers.
- **Frontmatter bundle paths**: leading `/` (e.g. `superseded_by: /business-rules/new-rule.md`). Link only to concepts that exist or are created in the run.
- **Extensions**: extra keys are allowed at any level; name them `x-<producer>-<name>` and preserve unknown/`x-*` keys on edit. The skill defaults to `x-wiki-*` for raw-source evidence and `x-codebase-*` for code evidence; if a bundle already uses another extension prefix (e.g. `x-kilo-raw-path`), preserve and reuse it.
- **Footnotes**: `[^id]` definitions in the body cite the evidence in human-readable form; labels equal a `sources[].id`.
- **No fabricated links or citations**: zero broken internal links in practice; broken targets are missing knowledge on read, not errors.

# 5. Obsidian and OpenWiki compatibility

- Standard relative markdown links make the vault navigable in Obsidian graph view, GitHub, and OpenWiki-style viewers.
- Keep `title`, `description`, `tags`, and `categories` consistent with directory-index entries.
- Use structured markdown: headings, lists, tables, fenced code, footnotes, and Mermaid (` ```mermaid `) for flows, state machines, dependency maps, and timelines.
- Prefer atomic notes linked together over long mixed pages; avoid Obsidian-only wikilinks and absolute local paths.
- Never write secrets, tokens, passwords, connection strings, or sensitive config values into wiki pages; reference config key names only.

# 6. Special files

## Root `index.md`

Frontmatter carries bundle metadata only:

```yaml
---
okf_version: "0.3"
title: "Bundle title"
description: "One routing sentence: what the bundle covers and when to use it."
---
```

Include `license` only when known. Body lists `overview.md` and each top-level directory as sections with `* [Title](path) - description` or `* [Directory](dir/) - description`. Tools that regenerate the root index must keep its frontmatter.

## Per-directory `index.md`

No frontmatter below the bundle root. One section per group with entries:

```markdown
# Concepts

* [Page title](page-title.md) - One-sentence description copied from frontmatter.
```

Every non-reserved page is listed exactly once; no orphans.

## `log.md`

No frontmatter. `# Wiki Log`, then `## YYYY-MM-DD` headings newest first; bullets begin with a bold operation:

```markdown
# Wiki Log

## 2026-12-19

* **Ingest**: [Source title](sources/source-slug.md) — created [Concept](concepts/concept-slug.md); updated [Overview](overview.md).
* **Lint**: Ran OKF v0.3 and index/link/evidence checks; fixed 2 broken links.
```

Operations: `**Init**`, `**Ingest**` (raw profile), `**Codebase Scan**`/`**Generate**` (codebase profile), `**Update**`, `**Query**`, `**Lint**`, `**Deprecation**`.

# 7. Profile references

- [Raw-source consolidation profile](raw-sources.md) — layout, vocabulary, provenance, ingest, templates, raw-profile `AGENTS.md` template.
- [Codebase profile](codebase.md) — layout, vocabulary, code evidence, business-rule extraction, templates, codebase `AGENTS.md` template.
- [Operations and validation](operations.md) — profile procedures, query contract, full lint checklist, failure mitigations, scale guidance.
