---
type: Reference
title: Documentation standards
description: "Documentation standards for this repository: OKF v0.3 bundle shape, Obsidian-ready wiki files, non-concept README, and skills-ref-valid Agent Skills."
categories: [References]
tags: [standards, documentation, okf, obsidian, agent-skills]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-20T19:15:00Z" }
---

# Documentation standards

- Use latest OKF format for every documentation
- Keep files obsidian-enabled (wiki-ready)

## OKF v0.3 bundle conventions

- The bundle root is this repository root: [`index.md`](../index.md) carries `okf_version: "0.3"`, `title`, and a routing `description`; [`overview.md`](../overview.md) is the current synthesis and [`log.md`](../log.md) records changes newest first.
- This repository uses the llm-wiki codebase-profile closed vocabulary. Types: `Business Rule`, `Domain Entity`, `Module`, `Process`, `API`, `Data Model`, `Integration`, `Decision`, `Synthesis`, `Playbook`, `Reference`. Categories (exactly one per page): `Overview`, `Synthesis`, `Business Rules`, `Codebase`, `Domain`, `References`. Current concept pages use `Reference` with category `References`; `overview.md` uses `Synthesis` with category `Overview`.
- Every non-reserved concept page has YAML frontmatter with `type`, `title`, one-sentence `description`, `categories`, `tags` (YAML list), `status`, and `generated: { by, at }`.
- Every directory has an `index.md` with no frontmatter, listing each page once as `* [Title](file.md) - description` copied from the page frontmatter. `index.md` and `log.md` are reserved filenames at every level.
- Non-concept files (`README.md`, `AGENTS.md`, `SKILL.md`) carry no `type`. `SKILL.md` frontmatter uses only fields allowed by the Agent Skills `skills-ref` validator: `name`, `description`, `license`, `allowed-tools`, `metadata`, `compatibility`.
- Profile-specific provenance keys (`x-wiki-raw-path`, `x-codebase-*`) are optional here because this repository is a self-contained documentation bundle with no separate raw-source or code-evidence layer; add them only when a page cites an external artifact.

## Paths, links, and obsidian compatibility

- Body links are relative markdown links (`../docs/standards.md`), once per section, never from headings or code blocks; no `[[wikilinks]]`; percent-encode spaces.
- Frontmatter bundle paths use a leading `/`; evidence resources use their scheme (`https:`, `codebase:`, `raw:`).
- Use Mermaid for flows, maps, and relationships, and standard markdown tables.
- Never write secrets, tokens, passwords, connection strings, or sensitive config values into documentation; reference config key names only.

## Operations

- Read [`AGENTS.md`](../AGENTS.md), root [`index.md`](../index.md), and the tail of [`log.md`](../log.md) before editing documentation.
- Update affected pages, directory indexes, and [`log.md`](../log.md); run the lint checklist in [operations.md](../skills/llm-wiki/references/operations.md) before finishing.
- Preserve human-written text, unknown keys, `x-*` extensions, and `verified` history on update; never fabricate `verified` events.

## Related

- [AGENTS.md](../AGENTS.md)
- [agentic-workflow skill](../skills/agentic-workflow/SKILL.md)
- [llm-wiki skill](../skills/llm-wiki/SKILL.md)
- [Wiki schema](../skills/llm-wiki/references/schema.md)
