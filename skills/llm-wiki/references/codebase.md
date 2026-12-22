---
type: Reference
title: "Codebase profile — business rules and code wiki"
description: "LLM wiki profile for generating an OKF v0.3 wiki from source code: layout, closed vocabulary, code evidence extensions, evidence hierarchy, business-rule mining, confidence labels, page templates, and AGENTS.md."
categories: [References]
tags: [llm-wiki, codebase, business-rules, evidence, okf, templates]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-19T18:48:00Z" }
---

# Codebase profile

Use this profile when the knowledge comes from **a source code repository**: source code, tests, schemas, migrations, configs, IaC, and existing docs. The codebase is the immutable evidence layer; the wiki explains business rules and code-related concepts with code-level provenance. Shared conventions are in [schema.md](schema.md); see [raw-sources.md](raw-sources.md) for the raw-source consolidation profile.

The goal is not a line-by-line code dump; it is a durable, evidence-backed explanation of **what the system guarantees** and **where the code enforces it**.

# 1. Bundle layout

```text
Wiki/                         # OKF v0.3 bundle root (marked by root index.md frontmatter)
├── index.md                  # bundle metadata; lists overview + directories
├── log.md                    # chronological update log (no frontmatter)
├── overview.md               # current synthesis (type: Synthesis, categories: [Overview])
├── business-rules/
│   ├── index.md
│   └── <slug>.md             # type: Business Rule
├── modules/
│   ├── index.md
│   └── <slug>.md             # type: Module
├── domain/
│   ├── index.md
│   └── <slug>.md             # type: Domain Entity | Process
├── contracts/
│   ├── index.md
│   └── <slug>.md             # type: API | Data Model | Integration
├── decisions/
│   ├── index.md
│   └── <slug>.md             # type: Decision
├── references/
│   ├── index.md
│   └── <slug>.md             # type: Reference (glossary, config/env keys)
└── synthesis/
    ├── index.md
    └── <slug>.md             # type: Synthesis | Playbook
```

- `index.md` and `log.md` are reserved at every level; one concept per file; stable kebab-case names.
- Reuse an existing bundle's directory/type names on refresh; do not create alternate spellings.

# 2. Closed type and category vocabulary

| Type | Default directory | Category (exactly one) | What it documents |
| --- | --- | --- | --- |
| `Business Rule` | `business-rules/` | `Business Rules` | One atomic rule, calculation, validation, permission, limit, state constraint, or invariant and its enforcement points. |
| `Domain Entity` | `domain/` | `Domain` | A core domain object, aggregate, value object, or concept with identity and invariants. |
| `Process` | `domain/` | `Domain` | A business workflow, use case, saga, job, scheduler, or state machine across steps. |
| `Module` | `modules/` | `Codebase` | A bounded context, service, package, layer, or significant code component. |
| `API` | `contracts/` | `Codebase` | An HTTP/RPC endpoint, command/query interface, event contract, webhook, or CLI surface. |
| `Data Model` | `contracts/` | `Codebase` | A table, schema, migration, index/constraint set, or persistent store model. |
| `Integration` | `contracts/` | `Codebase` | An external system, adapter, queue, third-party provider, or cross-service dependency. |
| `Decision` | `decisions/` | `References` | An architecture/business decision found in ADRs, docs, or code; label inferred decisions. |
| `Reference` | `references/` | `References` | Glossary term, config/env key reference, convention, or lookup table. Never include secrets. |
| `Synthesis` | `synthesis/` | `Synthesis` | Cross-cutting analysis, rule inventory, dependency map, risk landscape. `overview.md` uses this type with category `Overview`. |
| `Playbook` | `synthesis/` | `Synthesis` | Operational, onboarding, review, or maintenance procedure. |

Allowed category labels: `Overview`, `Synthesis`, `Business Rules`, `Codebase`, `Domain`, `References`.

# 3. Frontmatter and code evidence

Example — a business rule page:

```yaml
---
type: Business Rule
title: "Invoice total excludes tax"
description: "Orders are invoiced at subtotal plus shipping; tax is computed separately by the tax service."
categories: [Business Rules]
tags: [billing, invoice, tax, calculation]
status: stable
generated: { by: "kilo/deepseek-flash", at: "2026-12-19T18:48:00Z" }
x-codebase-commit: "<full git sha or snapshot id>"
x-codebase-confidence: confirmed
sources:
  - id: invoice-calc
    resource: "codebase://src/billing/invoice.ts"
    title: "src/billing/invoice.ts — calculateInvoice"
    x-codebase-path: "src/billing/invoice.ts"
    x-codebase-symbol: "calculateInvoice"
    x-codebase-lines: "42-78"
  - id: invoice-test
    resource: "codebase://tests/billing/invoice.test.ts"
    title: "tests/billing/invoice.test.ts — excludes tax"
    x-codebase-path: "tests/billing/invoice.test.ts"
    x-codebase-lines: "12-40"
---

# Rule

Invoices are calculated as `subtotal + shipping`; tax is excluded from this step.[^invoice-calc]

# Conditions

- Applies when an order reaches the `Invoice` state.[^invoice-calc]

# Outcomes

- The invoice total equals `subtotal + shipping`.[^invoice-calc]

# Exceptions

- Tax is calculated outside this repository by `tax-service`.[^invoice-test]

# Enforcement

- `src/billing/invoice.ts` → `calculateInvoice()` (L42–78).[^invoice-calc]

# Tests

- `tests/billing/invoice.test.ts` → "excludes tax from subtotal" (L12–40).[^invoice-test]

# Gaps

- Tax-service contract is not in this repository; confirm ownership with the billing team.

# Related

- [Billing module](../modules/billing.md), [Invoice entity](../domain/invoice.md), [Tax integration](../contracts/tax-service.md)
```

Code evidence lives outside the wiki bundle, so identify it with `resource: "codebase://<repo-relative-path>"` and extension keys:

| Extension key | Level | Value | Purpose |
| --- | --- | --- | --- |
| `x-codebase-path` | `sources[]` entry | repo-relative file path | Exact evidence file. |
| `x-codebase-symbol` | `sources[]` entry | function/class/route/table/constant name | Exact enforcement point. |
| `x-codebase-lines` | `sources[]` entry | `"42-78"` or `"42"` | Line range at the code snapshot. |
| `x-codebase-test` | `sources[]` entry | repo-relative test path + optional range | Test proof for the rule. |
| `x-codebase-commit` | page root | git SHA or snapshot id | Snapshot when evidence was read; drives drift checks. |
| `x-codebase-confidence` | page root | `confirmed` \| `inferred` \| `ambiguous` | Honesty label; `inferred`/`ambiguous` must be `status: draft`. |
| `x-codebase-snapshot` | page root | RFC 3339 date-time | Fallback snapshot marker without git. |
| `x-codebase-owner` | page root, optional | team/person handle from code/docs only | Never invent; omit when unknown. |

The `codebase:` scheme avoids treating a repo path as a bundle-relative path. Preserve any existing `x-*` prefix convention on refresh. Footnotes use source ids (`[^invoice-calc]`), never numbers. Never write secrets/tokens/credentials; config references use key names only.

# 4. Evidence hierarchy

Prefer stronger evidence when classifying a claim:

| Rank | Evidence | Examples | Use |
| --- | --- | --- | --- |
| 1 | Executable behavior | Unit/integration/e2e/contract tests, fixtures, migration constraints | Strongest proof that a rule exists. |
| 2 | Explicit enforcement code | Guards, validators, calculations, permission checks, state transition functions, DB constraints | Primary evidence for conditions/outcomes. |
| 3 | Explicit contracts and schemas | OpenAPI/JSON Schema, protobuf, GraphQL schema, DB schema/migrations, IaC | Contract and data constraints. |
| 4 | Explicit docs and comments | ADRs, READMEs, design docs, docstrings, issue references | Context/rationale; verify against code. |
| 5 | Naming and structure | Function/class/variable names, directory layout, inferred intent | **Weakest.** Mark `inferred`; never present as confirmed. |

If ranks conflict (e.g. a test expects a different outcome than implementation, or an ADR describes an old rule), mark `x-codebase-confidence: ambiguous`, `status: draft`, and record the contradiction in `# Gaps`.

# 5. Where business rules hide

| Code pattern | Look for | Likely wiki output |
| --- | --- | --- |
| Conditionals and guards | `if`/`else`, early returns, `throw`/error codes, middleware, policy modules, assertions | `Business Rule` (condition → outcome/exception). |
| Calculations | Money arithmetic, rounding, decimals, tax, discounts, pricing, interest, fees, proration | `Business Rule` + `Domain Entity`/`Reference` terms. |
| Authorization and permissions | Role checks, policy/ability files, ownership/tenant checks, scope decorators, ACLs | `Business Rule` + `Module`/`API`. |
| State and lifecycle | Status/state enums, transition functions, state machines, guards, soft deletes | `Business Rule` + `Process`/`Domain Entity`. |
| Limits and timing | Quotas, rate limits, thresholds, retries, backoff, expiry/TTL, windows, cutoffs | `Business Rule` + `Process`/`Integration`. |
| Workflows and jobs | Use-case handlers, orchestrators/sagas, schedulers, queues, idempotency keys | `Process` + linked rules. |
| Data integrity | Schema constraints, unique/foreign keys, checks, validation annotations, migrations, retention | `Data Model` + `Business Rule`. |
| Public contracts | Route/controller definitions, request/response DTOs, error catalogs, versioning, events/webhooks | `API` (+ `Integration` for external calls). |
| External systems | API clients, adapters, message brokers, provider SDKs, webhook handlers | `Integration`. |
| Configuration and flags | Env/config keys, feature flags, defaults, environment-specific branches | `Reference` (key names only, never values/secrets). |
| Decisions and rationale | ADRs, design docs, comments citing tickets/issues, workarounds | `Decision` (label inferred when no explicit record). |
| Tests | Test names and assertions describing behavior and edge cases | Test evidence for rules; missing tests become `# Gaps`. |

# 6. Extraction procedure

1. **Map the system.** Identify languages, build/package manifests, bounded contexts/modules, entry points (HTTP routes, CLI commands, consumers/jobs), data stores, external integrations, and the git commit/status snapshot.
2. **Walk primary flows end to end.** For each significant use case: entry point → handler/controller → domain/service layer → persistence → external calls/events. Follow failures and branches, not only the happy path.
3. **Extract atomic rules.** For each rule record plain-language statement, conditions/trigger, outcomes/side effects, exceptions, enforcement code (path, symbol, line range), tests or missing coverage, and related modules/entities/processes/APIs/data models/integrations.
4. **Cross-check with tests and schemas.** A rule backed by both enforcement code and a test is `confirmed`. Explicit code without a test can be `confirmed` but note missing coverage in `# Gaps`. Docs/comments without matching code are `ambiguous` until verified.
5. **De-duplicate and merge.** Merge repeated guards/equivalent branches into one rule; split unrelated conditions into separate rules. Give each rule a stable kebab-case slug stating the behavior (e.g. `invoice-total-excludes-tax.md`).
6. **Classify confidence.**
   - `confirmed` — explicit in enforcement code and/or tests/schemas; observable directly.
   - `inferred` — derived from naming, comments, docs, or indirect behavior; not explicitly enforced/tested.
   - `ambiguous` — conflicting code/tests/docs or intent unclear.
   `inferred` and `ambiguous` pages MUST be `status: draft` and state uncertainty in `# Gaps`.
7. **Record gaps instead of guessing.** Missing owners, SLAs, review dates, business rationale, external contracts, or unimplemented branches are `# Gaps` items and questions for the user.
8. **Link the graph.** Connect rules to enforcing module(s), owning domain entity/process, contract(s), data model(s), tests, and related rules; add back-links from module/process/entity pages.
9. **Snapshot evidence.** Record `x-codebase-commit` (or `x-codebase-snapshot`) on every generated page.

# 7. Business rule quality bar

A good business-rule page states one rule in plain language a product owner can review; says when it applies and what it produces including exceptions; points to exact enforcement/test evidence; distinguishes confirmed behavior from inferred intent; links related rules/entities/processes/contracts instead of duplicating; lists open gaps; and avoids copying whole functions or secrets.

Avoid: a page per function; restating every line; mixing unrelated rules; treating comments as policy; claiming a rule from a function name alone; inventing business rationale.

# 8. Evidence citation format

- Enforcement: `src/billing/invoice.ts` → `calculateInvoice()` (L42–78).
- Test: `tests/billing/invoice.test.ts` → "excludes tax from subtotal" (L12–40).
- Schema/migration: `migrations/2026_01_invoices.sql` → `invoices` table (L1–30).
- Config: `config/billing.yaml` → `invoice.rounding` key (name only, never sensitive value).
- Decision: `docs/adr/0007-invoice-rounding.md` (if present).

Frontmatter sources pattern:

```yaml
sources:
  - id: invoice-calc
    resource: "codebase://src/billing/invoice.ts"
    title: "src/billing/invoice.ts — calculateInvoice"
    x-codebase-path: "src/billing/invoice.ts"
    x-codebase-symbol: "calculateInvoice"
    x-codebase-lines: "42-78"
  - id: invoice-test
    resource: "codebase://tests/billing/invoice.test.ts"
    title: "tests/billing/invoice.test.ts — excludes tax"
    x-codebase-path: "tests/billing/invoice.test.ts"
    x-codebase-lines: "12-40"
```

Body footnotes:

```markdown
Invoices are calculated as `subtotal + shipping`; tax is excluded from this step.[^invoice-calc]

[^invoice-calc]: `src/billing/invoice.ts` — `calculateInvoice()` (L42–78)
[^invoice-test]: `tests/billing/invoice.test.ts` — "excludes tax from subtotal" (L12–40)
```

The footnote label MUST equal a `sources[].id`.

# 9. Page templates

Use the frontmatter from §3 as the base for every content page; add `x-codebase-commit` (or `x-codebase-snapshot`) and `x-codebase-confidence` to content pages. `overview.md` uses `type: Synthesis` and `categories: [Overview]`; synthesis/playbook pages use `categories: [Synthesis]`.

## Business Rule

Body order: `# Rule`, `# Conditions`, `# Outcomes`, `# Exceptions`, `# Enforcement`, `# Tests`, `# Gaps`, `# Related` (see full example in §3). Each section carries citations for specific claims.

## Module

Body headings: `# Purpose`, `# Responsibilities`, `# Entry Points`, `# Dependencies and Consumers`, `# Data and External Calls`, `# Business Rules Implemented`, `# Evidence`, `# Gaps`, `# Related`.

## Process (workflow, use case, saga, job, state machine)

````markdown
# Trigger

<Event/request/schedule that starts the process.>

# Steps

1. <Step> — `<path>` / `<symbol>()`.
2. <Step> — `<path>` / `<symbol>()`.

# Decisions and Branches

- <Branch condition → outcome; link Business Rule pages.>

# Outcomes and Side Effects

- <State changes, events, notifications, external calls.>

# Failures and Recovery

- <Retries, compensation, idempotency, dead-letter behavior.>

# Diagram

```mermaid
flowchart TD
  A[Trigger] --> B[Step]
  B --> C{Decision}
```

# Related

- [<Rule>](../business-rules/<slug>.md), [<Entity>](<slug>.md), [<Integration>](../contracts/<slug>.md)

# Gaps

- <Unknowns.>
````

## Domain Entity

Body headings: `# Definition`, `# Identity and Fields`, `# Invariants` (link rules), `# Lifecycle and States`, `# Relationships`, `# Evidence`, `# Gaps`, `# Related`.

## API

Body headings: `# Contract` (method/path or command/query, request/response), `# Authentication and Authorization` (link rules), `# Errors`, `# Validation and Business Rules` (link rules), `# Versioning and Compatibility`, `# Evidence`, `# Gaps`, `# Related`.

## Data Model

Body headings: `# Schema` (table/fields/types/constraints), `# Keys and Indexes`, `# Lifecycle and Retention` (link rules), `# Migrations`, `# Consumers` (link modules/APIs), `# Evidence`, `# Gaps`, `# Related`.

## Integration

Body headings: `# System and Purpose`, `# Direction and Protocol`, `# Data Exchanged`, `# Failure Handling and Retries`, `# Configuration` (key names only, no secrets), `# Business Rules` (link rules), `# Evidence`, `# Gaps`, `# Related`.

## Decision

Body headings: `# Context`, `# Decision`, `# Consequences`, `# Alternatives Considered` (if documented), `# Status` (accepted/proposed/inferred), `# Evidence`, `# Gaps`, `# Related`. If no ADR/design record exists, label it `inferred` and `status: draft`.

## Reference

Body headings: `# Definition` or `# Keys` (table: key, default/behavior, consumers — omit secret values), `# Usage`, `# Caveats`, `# Evidence`, `# Gaps`, `# Related`. Never write secrets, tokens, passwords, or connection strings.

## Overview

`Wiki/overview.md`: `type: Synthesis`, `categories: [Overview]`. Body headings: `# Thesis`, `# System Map` (Mermaid bounded contexts/modules), `# Business Rules by Domain` (linked summary table), `# Core Processes`, `# Contracts and Data`, `# Risks, Contradictions, and Gaps`, `# Coverage and Evidence` (snapshot commit, modules/rules covered, pages missing evidence), `# Next Questions`.

## Synthesis / Playbook

`type: Synthesis` or `Playbook`, `categories: [Synthesis]`. Body: question/objective, evidence-backed analysis or ordered steps, decision/alternatives table, risks/gaps, related pages/sources with code-level citations.

# 10. Scope and scale

- Start with the highest-value bounded contexts and rule families; do not document every file in a large repository in one pass.
- For huge repositories, produce `overview.md`, module maps, and the most consequential rules first, then expand with clearly cited `status: draft` pages and gaps.
- Around 100 pages, root + directory indexes suffice; for hundreds/thousands keep per-directory indexes and add search (e.g. qmd or Knowledge Compiler), recording the tooling change in the schema.
- Prefer human-reviewable rule pages over exhaustive code-to-markdown dumps; link to code paths for detail.

# 11. Copyable `AGENTS.md` template (codebase profile)

Create at the target repo root if missing; if `AGENTS.md` exists, preserve existing instructions and merge this schema section.

```markdown
# AGENTS.md — Codebase Wiki Schema

This repository maintains an OKF v0.3 / OpenWiki-shaped markdown wiki generated from source code. Read this file before touching the wiki.

## Layers and ownership

| Layer | Location | Owner | Rule |
| --- | --- | --- | --- |
| Code evidence | Source code, tests, schemas, migrations, configs, docs | Humans/tools | Immutable during wiki operations; read only; source of truth. |
| Wiki | `Wiki/` | LLM | OKF v0.3 bundle; LLM writes, links, refreshes, lints. |
| Schema | `AGENTS.md` | Human + LLM | Conventions and workflows. |
| Method (optional) | `METHOD.md` | LLM | How the wiki was generated and validated. |

## Bundle layout

`Wiki/index.md` (root frontmatter), `Wiki/log.md`, `Wiki/overview.md`; per-directory `index.md`; directories `business-rules/`, `modules/`, `domain/`, `contracts/`, `decisions/`, `references/`, `synthesis/`.

Reserved filenames at every level: `index.md`, `log.md`. One concept per file, stable kebab-case, never only case-different paths.

## Closed type and category vocabulary

Types: `Business Rule`, `Domain Entity`, `Module`, `Process`, `API`, `Data Model`, `Integration`, `Decision`, `Synthesis`, `Playbook`, `Reference`. `overview.md` uses `Synthesis`.

Categories (exactly one): `Overview`, `Synthesis`, `Business Rules`, `Codebase`, `Domain`, `References`.

## Frontmatter (OKF v0.3)

Every non-reserved `.md` under `Wiki/` starts with parseable YAML frontmatter and a non-empty `type`; root `index.md` has `okf_version: "0.3"`, `title`, routing `description`, optional `license`; subdirectory indexes and `log.md` have no frontmatter.

Required: `type`, `title`, `description`. Recommended/useful: `categories`, `tags`, `status`, `generated`, `stale_after` (only when a review cycle is known), `sources`, `x-codebase-commit`, `x-codebase-confidence`.

Code evidence entries use stable `id`, `resource: "codebase://<repo-relative-path>"`, `title`, and `x-codebase-path`, `x-codebase-symbol`, `x-codebase-lines`. Cite claims with footnotes keyed by `sources[].id`.

Rules:
- Write only what code, tests, schemas, or explicit docs support; label inferred/ambiguous rules `status: draft` and `x-codebase-confidence: inferred|ambiguous`.
- Never fabricate `verified`. Only current verifications count (`verified.at >= generated.at`); actors are `<producer>/<version>` or `human:<id>`/`team:<id>`/`process:<id>`.
- Preserve unknown keys, `x-*` extensions, `verified` history, and human-written text on edit.
- `superseded_by` uses leading `/` bundle paths; deprecated pages keep their file and forward to replacements.
- No secrets in wiki pages.

## Links and formatting

Body links are relative markdown links (no `[[wikilinks]]`); frontmatter path fields use leading `/` for bundle paths. Use Mermaid diagrams and footnotes; link only to existing/new concepts.

## Operations

### Generate / refresh
1. Inventory code evidence and record the commit snapshot.
2. Extract business rules and code concepts; record enforcement points, tests, and confidence.
3. Plan one concept per file; if more than 10 files, show the plan first.
4. Write pages, link them, update directory indexes and root index if needed, append to `Wiki/log.md`.
5. Lint before finishing.

### Query
Read root `index.md`, then relevant directory index, then pages and code evidence. Answer with citations, trust tier/status/freshness, and gaps. Follow `superseded_by`. File valuable answers back as synthesis/business-rule pages when warranted; log the query.

### Lint
Check OKF conformance, closed types, categories, evidence paths/line ranges, relative links, index coverage, log format, trust honesty, stale/deprecated pages, code drift since `x-codebase-commit`, no secrets, and unchanged source tree.

## Session checklist

1. Read `AGENTS.md`, root `Wiki/index.md`, and the tail of `Wiki/log.md`.
2. For generate/refresh: confirm code scope and snapshot; read evidence; update only supported content; update indexes/log; lint.
3. For query: answer with citations/trust/status/freshness; file back if valuable; log.
4. Report validation results and gaps honestly.
```

# 12. Related references

- [Shared schema](schema.md)
- [Raw-source consolidation profile](raw-sources.md)
- [Operations and validation](operations.md)
