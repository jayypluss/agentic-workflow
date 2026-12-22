# AGENTS.md

- Use latest OKF format for every documentation
- Keep files obsidian-enabled (wiki-ready)
- Do not add OKF frontmatter to `README.md`; it is intentionally a non-concept file.
- Skills must conform to the Agent Skills `skills-ref` validator. Do not add top-level `type` or other non-allowed fields to `SKILL.md`; use only `name`, `description`, `license`, `allowed-tools`, `metadata`, and `compatibility`.

## What this repository is

The **public, shareable layer** of the agentic workflow system: the `agentic-workflow` process skill, the general agent definitions (Generalists, Specialists, Dev Loop), the generic Hermes harness page, the `agent-roster-sync` and `llm-wiki` skills, and the documentation standards for this bundle. The private personal layer (personal agent definitions and persona assets, a real harness record, personal working skills, a generated OpenWiki) lives in the companion `personal-agentic-workflow` repo, which the `agent-roster-sync` skill reads when installed with it (`--personal-repo` or `$AGENTIC_WORKFLOW_PERSONAL_REPO`). Keep this repo free of machine-specific paths, personal handles and personal workspace names; general definitions must read as templates anyone can install.

## LLM Wiki Schema (OKF v0.3 / OpenWiki-compatible)

This repository is a self-contained documentation bundle maintained with the principles in [`skills/llm-wiki/SKILL.md`](skills/llm-wiki/SKILL.md). Read this file before touching the documentation.

### Layers and ownership

| Layer | Location | Owner | Rule |
| --- | --- | --- | --- |
| Documentation bundle | Repository root: `index.md`, `overview.md`, `log.md`, concept directories | LLM | OKF v0.3 bundle; LLM writes, links, refreshes, and lints pages. |
| Schema | `AGENTS.md`, `docs/standards.md` | Human + LLM | Closed vocabulary, conventions, and workflows; co-evolve deliberately. |
| Log | `log.md` | LLM | Chronological update log, newest first; no frontmatter. |
| Non-concept files | `README.md`, `AGENTS.md`, `SKILL.md` | Human + LLM | No `type`; `SKILL.md` frontmatter conforms to `skills-ref`. |

There is no separate immutable raw-source or code-evidence layer in this repository; the documentation pages are the source of truth. Do not invent provenance keys, line ranges, URLs, owners, or external sources.

### Bundle layout

- Bundle root: repository root, marked by `index.md` with `okf_version: "0.3"`, `title`, and a routing `description`; no other concept keys in root frontmatter.
- Special files: `index.md` (bundle/directory catalog, reserved) and `log.md` (reserved); `overview.md` is the current synthesis (`type: Synthesis`, `categories: [Overview]`).
- Directories: `agents/`, `docs/`, `harness/`, `skills/`, with nested skill reference directories. Every directory has its own `index.md` (no frontmatter) listing every non-reserved page once as `* [Title](relative-file.md) - description` copied from page frontmatter.
- One concept per file, stable kebab-case, never case-only-different paths.

### Closed type and category vocabulary

This bundle uses the llm-wiki codebase-profile vocabulary. Types: `Business Rule`, `Domain Entity`, `Module`, `Process`, `API`, `Data Model`, `Integration`, `Decision`, `Synthesis`, `Playbook`, `Reference`. Categories (exactly one per page): `Overview`, `Synthesis`, `Business Rules`, `Codebase`, `Domain`, `References`. Current pages use `Reference` (`categories: [References]`) and `Synthesis` (`categories: [Overview]`). Do not invent types or categories; update this schema first if the vocabulary must change.

### Frontmatter (OKF v0.3)

Every non-reserved `.md` under the bundle (excluding non-concept files) starts with parseable YAML frontmatter: `type`, `title`, one-sentence `description`, `categories`, `tags` (YAML list), `status` (`draft` | `stable` | `deprecated`), and `generated: { by, at }`. Add `stale_after` only when a known review cycle exists; add `sources` only when citing real evidence. `superseded_by` uses leading `/` bundle paths. Preserve unknown keys, `x-*` extensions, `verified` history, and human-written text on edit; never fabricate `verified` events or human ids.

### Paths and links

Body links are relative markdown links (no `[[wikilinks]]`), once per section, never from headings or code blocks; percent-encode spaces. Frontmatter path fields use leading `/` for bundle paths; evidence resources use their scheme (`https:`, `codebase:`, `raw:`). Use Mermaid diagrams and structured markdown. No secrets, tokens, passwords, connection strings, or sensitive config values.

### Operations

- **Update**: read this file, root `index.md`, affected directory `index.md` files, and the tail of `log.md`; edit pages and links; update affected directory indexes and root index when directories/pages change; append an `**Update**` entry to `log.md`; lint.
- **Query**: read root `index.md`, then the relevant directory `index.md`, then only needed pages; answer with links to pages and report status/freshness; file valuable answers back as pages and log `**Query**`.
- **Lint**: check OKF frontmatter/types/categories, relative links, index coverage, reserved filenames, log format, non-concept files, `skills-ref` compliance, trust honesty, and absence of `[[wikilinks]]` and secrets.

### Session checklist

1. Read `AGENTS.md`, root `index.md`, and the tail of `log.md`.
2. Make changes against the closed vocabulary and schema; preserve human-written text and unknown keys.
3. Update affected directory indexes, root index (if structure changed), and `log.md`.
4. Run lint checks and report validation results and gaps honestly.
