---
type: Reference
title: "Raw-source consolidation profile"
description: "LLM wiki profile for consolidating clippings, articles, notes, transcripts, and datasets into an OKF v0.3 wiki: immutable Raw/ layer, source summaries, concepts, entities, synthesis, provenance, ingest procedure, templates, and AGENTS.md."
categories: [References]
tags: [llm-wiki, raw-sources, ingest, okf, openwiki]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-19T18:48:00Z" }
---

# Raw-source consolidation profile

Use this profile when the knowledge comes from **raw sources** — web clippings, articles, papers, transcripts, notes, datasets, or similar files — rather than from a codebase. The raw layer is immutable and authoritative; the wiki layer summarizes, cross-references, and synthesizes it. Shared conventions (OKF v0.3 frontmatter, paths, trust/lifecycle, Obsidian/OpenWiki shape) are in [schema.md](schema.md).

# 1. Bundle layout

```text
Raw/Clippings/                 # immutable raw inputs (outside the OKF bundle)
Wiki/                          # OKF v0.3 bundle root (marked by root index.md frontmatter)
├── index.md                   # bundle metadata; lists overview + directories
├── log.md                     # chronological update log (no frontmatter)
├── overview.md                # current synthesis (type: Synthesis, categories: [Overview])
├── sources/
│   ├── index.md
│   └── <slug>.md              # one summary per raw source (type: Source Summary)
├── concepts/
│   ├── index.md
│   └── <slug>.md              # concept/pattern/tool/domain pages (type: Concept)
├── entities/
│   ├── index.md
│   └── <slug>.md              # people, organizations, products (type: Entity)
└── synthesis/
    ├── index.md
    └── <slug>.md              # comparisons, landscapes, playbooks (type: Synthesis | Playbook)
```

- `Raw/` (default `Raw/Clippings/`) is the immutable source of truth, outside the OKF bundle. Read only; never edit, move, rename, or delete raw files during wiki operations.
- Every directory under `Wiki/` has an `index.md`; `index.md` and `log.md` are reserved filenames.
- One concept per file, stable kebab-case; reuse an existing bundle's layout on refresh.
- If raw files are large or binary, keep the raw file where it is and summarize/extract into the source page; non-markdown raw files are allowed as evidence outside the bundle.

# 2. Closed type and category vocabulary

| Type | Default directory | Category (exactly one) | What it documents |
| --- | --- | --- | --- |
| `Source Summary` | `sources/` | `Sources` | One raw source: metadata, core claims, evidence, caveats/contradictions, key entities/concepts, original URL. |
| `Concept` | `concepts/` | `Concepts` | A concept, pattern, tool, standard, or domain topic synthesized across sources. |
| `Entity` | `entities/` | `Entities` | A person, organization, product, project, or other named actor. |
| `Synthesis` | `synthesis/` | `Synthesis` | Cross-source comparison, landscape, analysis, or overview. `overview.md` uses this type with category `Overview`. |
| `Playbook` | `synthesis/` | `Synthesis` | Practical repeatable procedure derived from sources. |

Allowed category labels: `Overview`, `Synthesis`, `Concepts`, `Entities`, `Sources`. Do not invent new types without updating the schema and target `AGENTS.md`.

# 3. Provenance and frontmatter

Every `Source Summary` records the original URL (when one exists) in `resource` and `sources[].resource`, and records the local raw clipping in an extension key `x-wiki-raw-path` (relative to the source page). Raw clippings live outside the OKF bundle; consumers only need the URL/identifier. If a bundle already uses another extension prefix (e.g. `x-kilo-raw-path`), preserve and reuse it.

Example — `sources/example-source.md`:

```yaml
---
type: Source Summary
title: "Source Title"
description: "One-sentence summary of what the source claims and why it matters."
resource: "https://example.com/original-article"
categories: [Sources]
tags: [topic, subtopic, source]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-19T18:48:00Z" }
stale_after: "2027-06-30T00:00:00Z"   # only when a known review cycle exists
sources:
  - id: example-source
    resource: "https://example.com/original-article"
    title: "Source Title"
x-wiki-raw-path: "../../Raw/Clippings/Source Title.md"
---

# Summary

<What the source is and its core thesis.>[^example-source]

# Core Claims

- <Claim with evidence from the source.>[^example-source]

# Evidence

- <Facts, examples, data, quotes or paraphrase.>

# Caveats and Contradictions

- <Self-reported/secondary claims, limitations, conflicts with other sources.>

# Key Entities and Concepts

- <Links to related entity/concept pages.>

# Related

- <Concept/entity/synthesis links.>

[^example-source]: "Source Title" — https://example.com/original-article
```

Rules:

- **Original URL**: use the real URL in `resource` and `sources[].resource`; never invent a URL. If the raw source has no URL (e.g. a local note or dataset), use a stable raw identifier such as `raw://Raw/Clippings/<filename>` instead.
- **Raw path**: `x-wiki-raw-path` is relative to the bundle file and must point to an existing file. Never modify or move raw files to satisfy a path.
- **Concept/synthesis provenance**: every `Concept`, `Entity`, `Synthesis`, and `Playbook` page cites the source summaries it derives from in `sources` with leading `/sources/<slug>.md` bundle paths. A page citing only other wiki pages without a path back to raw sources is a red flag.
- **Footnotes**: cite specific claims with `[^sources-id]` labels, never numbered labels.
- **Secondary/self-reported claims**: label them explicitly; do not present them as independently confirmed.
- **Contradictions and version drift**: record explicitly on the affected page (e.g. "Contradictions and version notes") rather than silently resolving.
- **Trust**: agent-generated pages are `unverified`; omit `verified` unless a real verification occurred per [schema.md](schema.md). `status: draft` for incomplete pages; `deprecated` + `superseded_by` for retired concepts.
- **Freshness**: set `stale_after` on creation only when a known review cycle exists (e.g. a vault's six-month policy); never guess a date.

# 4. Ingest procedure (one source at a time by default)

1. **Read** the raw file in `Raw/` without modifying it; confirm it exists and is in scope.
2. **Extract**: title, author/publisher, date, core claims, evidence, caveats/contradictions, key entities/concepts, original URL.
3. **Write the source summary** `Wiki/sources/<slug>.md` (`type: Source Summary`, `categories: [Sources]`) with URL/identifier provenance and `x-wiki-raw-path`.
4. **Integrate** into affected `concepts/`, `entities/`, and `synthesis/` pages: add new information, cross-links, version notes, and explicit contradictions. A single source may touch 10–15 pages.
5. **Book-keep**: update affected directory `index.md` files, root `Wiki/index.md` if directories/top-level pages appear, and append an `**Ingest**` entry to `Wiki/log.md`.
6. **Lint** all checks in [operations.md](operations.md); fix issues before reporting.

Optional: batch-ingest multiple sources when the user asks; still create one source summary per raw file and update shared pages consistently.

# 5. Refresh and query

- **Refresh**: new raw source → ingest it and reconcile contradictions across affected pages; never rewrite raw files or sync raw paths by editing them. Stale pages flagged by `stale_after` are listed for re-review; re-read the raw source and re-cite.
- **Query**: read root `index.md`, then relevant directory index, then only needed pages and source summaries/raw clippings. Answer with citations to wiki pages and raw sources/URLs; report trust tier, status, and freshness; flag secondary/self-reported claims; file valuable answers back as synthesis/concept pages and log `**Query**`. Full query contract in [operations.md](operations.md).

# 6. Page templates

## Source Summary

Frontmatter as in §3. Body headings: `# Summary`, `# Core Claims`, `# Evidence`, `# Caveats and Contradictions`, `# Key Entities and Concepts`, `# Related`. Use footnotes keyed to `sources[].id` for specific claims.

## Concept

```yaml
---
type: Concept
title: "Concept name"
description: "One-sentence definition/summary."
categories: [Concepts]
tags: [topic, subtopic]
status: stable
generated: { by: "<tool>/<model>", at: "<RFC 3339 UTC>" }
sources:
  - id: <source-id>
    resource: "/sources/<source-slug>.md"
    title: "<Source Summary title>"
---
```

Body headings: `# Definition`, `# Why it matters`, `# How it works` (or `# Key properties`), `# Tensions and caveats`, `# Related`, `# Sources` (or footnote citations). Link related concepts/entities/synthesis.

## Entity

```yaml
---
type: Entity
title: "Entity name"
description: "One-sentence identification."
categories: [Entities]
tags: [entity, role]
status: stable
generated: { by: "<tool>/<model>", at: "<RFC 3339 UTC>" }
sources:
  - id: <source-id>
    resource: "/sources/<source-slug>.md"
    title: "<Source Summary title>"
---
```

Body headings: `# What it is`, `# Role and contributions`, `# Related`, `# Sources` (or footnote citations).

## Synthesis / Playbook

`type: Synthesis` or `Playbook`, `categories: [Synthesis]`. Body headings for Synthesis: `# Question / Thesis`, `# Analysis`, `# Comparison` (table when useful), `# Evidence and contradictions`, `# Gaps`, `# Related`. For Playbook: `# When to use`, `# Procedure` (numbered steps), `# Pitfalls`, `# Verification`, `# Related`. Cite source summaries with `/sources/<slug>.md` paths and footnotes.

## Overview

`Wiki/overview.md`: `type: Synthesis`, `categories: [Overview]`. Body: `# Thesis`, `# What the corpus covers`, `# Key tensions to keep visible`, `# State of this wiki`, `# Next questions and gaps`, with links to key pages and sources.

# 7. Copyable `AGENTS.md` template (raw-source profile)

Create at the target repo root if missing; if `AGENTS.md` exists, preserve existing instructions and merge this schema section.

```markdown
# AGENTS.md — LLM Wiki Schema (OKF v0.3 / OpenWiki-compatible)

This vault uses the raw-source consolidation profile. Read this file before touching the wiki.

## Layers and ownership

| Layer | Location | Owner | Rule |
| --- | --- | --- | --- |
| Raw sources | `Raw/Clippings/` | Human | Immutable. Read only; never edit/move/rename/delete. Source of truth. |
| Wiki | `Wiki/` | LLM | OKF v0.3 bundle; LLM writes, links, refreshes, lints. |
| Schema | `AGENTS.md` | Human + LLM | Conventions and workflows. |
| Method (optional) | `METHOD.md` | LLM | How the wiki was instantiated and validated. |

## Bundle layout

Root `Wiki/index.md` (frontmatter), `Wiki/log.md`, `Wiki/overview.md`, and directories `sources/`, `concepts/`, `entities/`, `synthesis/`, each with its own `index.md`. Reserved filenames at every level: `index.md`, `log.md`. One concept per file, stable kebab-case, never case-only-different paths.

## Closed type and category vocabulary

Types: `Source Summary`, `Concept`, `Entity`, `Synthesis`, `Playbook`. `overview.md` uses `type: Synthesis`.
Categories (exactly one): `Overview`, `Synthesis`, `Concepts`, `Entities`, `Sources`.

## Frontmatter (OKF v0.3)

Every non-reserved `.md` under `Wiki/` starts with parseable YAML frontmatter and a non-empty `type`; root `index.md` has `okf_version: "0.3"`, `title`, routing `description`, optional `license`; subdirectory indexes and `log.md` have no frontmatter.

Each page: `type`, `title`, one-sentence `description`, `categories`, `tags` (YAML list), `status`, `generated: { by, at }`, optional `stale_after` only when a known review cycle exists, `sources`.

Source provenance: every `Source Summary` records original URL (or `raw://` identifier when none) in `resource` and `sources[].resource`, and records the local raw clipping in `x-wiki-raw-path` (relative to the bundle file). Concept/entity/synthesis pages cite source summaries with leading `/sources/<slug>.md` paths. Footnotes use `sources[].id` labels, never numbers.

Trust: never fabricate `verified`. Only current verifications count (`verified.at >= generated.at`); actors are `<producer>/<version>` or `human:<id>`/`team:<id>`/`process:<id>`; only `human:` earns human-reviewed. Preserve unknown keys, `x-*` extensions, `verified` history, and human-written text on edit. `superseded_by` uses leading `/` bundle paths.

## Paths and links

Body links are relative markdown links (no `[[wikilinks]]`); frontmatter path fields use leading `/` bundle paths; never invent links/citations. Use Mermaid and structured markdown. No secrets.

## Operations

- **Ingest**: read raw source without editing; extract metadata/claims/evidence/caveats/entities/concepts/URL; write `sources/<slug>.md`; update concepts/entities/synthesis; update directory/root indexes; append `**Ingest**` to `log.md`; lint.
- **Query**: read root index → directory index → needed pages/sources; answer with citations and trust/status/freshness; flag secondary/self-reported claims; file valuable answers back as synthesis/concept pages; log `**Query**`.
- **Lint**: check frontmatter/types/categories, URL/raw provenance, `Raw/` inventory untouched, relative links, index coverage, log format, trust honesty, stale/deprecated pages, contradictions, preserved keys.

## Session checklist

1. Read `AGENTS.md`, root `Wiki/index.md`, and the tail of `Wiki/log.md`.
2. Ingest: confirm raw file unchanged; summarize; update pages/indexes/log; lint.
3. Query: cite sources and report trust/status/freshness; file back if valuable; log.
4. Report validation results and gaps honestly.
```

# 8. Related references

- [Shared schema](schema.md)
- [Codebase profile](codebase.md)
- [Operations and validation](operations.md)
