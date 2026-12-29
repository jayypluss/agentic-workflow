---
type: Synthesis
title: agentic-workflow overview
description: "Current synthesis of this OKF v0.3 bundle: the agentic-workflow process layer, the general agent definitions, Hermes harness setup, the agent-roster-sync, llm-wiki, and manager-watch skills."
categories: [Overview]
tags: [overview, agentic-workflow, okf, llm-wiki, agents, dev-loop]
status: stable
generated: { by: "hermes/deepseek-flash", at: "2026-12-22T02:30:00Z" }
---

# Thesis

This repository is a reusable, stack-independent process layer for AI-assisted software development, packaged with client-agnostic agent definitions (Generalists, Specialists and the walled Dev Loop), Hermes harness setup, an `agent-roster-sync` skill that turns the definitions into a Hermes agent roster, an `llm-wiki` skill for generating and maintaining OKF v0.3 wikis, and a `manager-watch` skill for the Manager's recurring per-project watch over ongoing work. It treats AI as an engineering-team multiplier: requirements become specs, specs become tasks, and tasks become independently validated changes. See [agentic-workflow skill](skills/agentic-workflow/SKILL.md) and [AI workflow loops](skills/agentic-workflow/references/ai-workflow-loops.md).

# What the corpus covers

| Area | Entry point | What it covers |
| --- | --- | --- |
| Process layer | [agentic-workflow skill](skills/agentic-workflow/SKILL.md) | Techniques (SDD, BDD, modular/DDD, multi-agent, TDD, CI gates), seven-stage workflow, agent roster, procedure, pitfalls, verification. |
| Full workflow specification | [AI workflow loops](skills/agentic-workflow/references/ai-workflow-loops.md) | Extended workflow, agent setup, model-selection thresholds, hierarchical orchestration, and context engineering. |
| Agent definitions | [General agents definitions](agents/general-agents-definitions.md) | Handles and descriptions for Generalists, Specialists, and the thirteen Dev Loop agents including Manager. |
| Client harness | [Hermes](harness/hermes.md) | Profiles as agents, the shared skills library, and the roster table maintained by the sync script. |
| Agent roster sync | [agent-roster-sync skill](skills/agent-roster-sync/SKILL.md) | Creates missing Hermes agents and updates existing ones from the definitions: repo change history, drift detection, persona and block assets, reverse push, optional personal companion repo, machine-local config file, and verification. |
| Wiki generation and maintenance | [llm-wiki skill](skills/llm-wiki/SKILL.md) | Raw-source consolidation and codebase profiles; shared schema, templates, provenance, trust/lifecycle, refresh, query, and lint. |
| Manager watch | [manager-watch skill](skills/manager-watch/SKILL.md) | One recurring Manager cron watch per project/repo: live-work snapshot (kanban, cron, sessions, worktrees), stuck/overlap/token-spend checks, report and block/close/re-arm rules. |
| Machine provisioning | [hermes-setup skill](skills/hermes-setup/SKILL.md) | `--check` / `--apply` / `--capture` from the public baseline plus an optional personal setup file: root config, plugins, skills library, roster, profiles, cron, env checks. |
| Documentation standards | [Documentation standards](docs/standards.md) | OKF v0.3 bundle conventions, Obsidian-ready links, and skills-ref requirements for this repository. |
| Repository reference | [Repository reference](docs/reference.md) | Full file map, client skills directories, companion repo contract and config file, and validator setup. |
| Setup playbook | [Provisioning a Hermes install](docs/setup.md) | Replicating preferences, plugins, skills library, agents, per-profile config and cron onto a fresh Hermes install, with the hermes-setup engine. |

## Documentation map

```mermaid
flowchart TD
  Root["index.md"] --> Overview["overview.md"]
  Root --> Agents["agents/"]
  Root --> Docs["docs/"]
  Root --> Harness["harness/"]
  Root --> Skills["skills/"]
  Skills --> AW["agentic-workflow/SKILL.md"]
  Skills --> ARS["agent-roster-sync/SKILL.md"]
  Skills --> LW["llm-wiki/SKILL.md"]
  Skills --> MW["manager-watch/SKILL.md"]
  Skills --> HS["hermes-setup/SKILL.md"]
  Docs --> Setup["setup.md"]
  AW --> Loops["references/ai-workflow-loops.md"]
  ARS --> Sync["scripts/sync_agents.py"]
  ARS --> Personas["assets/personas.json"]
  ARS --> Blocks["assets/blocks.json"]
  ARS --> Split["references/repo-split.md"]
  LW --> LWRefs["references/"]
  MW --> MWS["scripts/manager_watch.py"]
  Agents --> General["general-agents-definitions.md"]
  Harness --> Hermes["hermes.md"]
  Docs --> Standards["standards.md"]
  Docs --> Ref["reference.md"]
```

# Key tensions to keep visible

- **Client-agnostic specs vs Hermes-specific wiring:** workflow rules stay client-agnostic while Hermes profiles (`~/.hermes/profiles/`) and harness configuration are isolated in client setup.
- **Shareable general definitions vs personal agents:** Generalists, Specialists and the Dev Loop live here; a personal companion repo (read by the sync skill's `--personal-repo` / `$AGENTIC_WORKFLOW_PERSONAL_REPO`) adds a `Personal` section without leaking into this bundle.
- **Shareable script vs machine-local setup:** the sync script, skills and docs hold no workspace paths or repo URLs — repo locations and clone URLs resolve from flags, environment variables, or `agent-roster-sync.json` in the Hermes home, and the shared `SOUL.md` blocks live in `assets/blocks.json` as data.
- **Documentation hierarchy vs issue tracking:** every step is documented in the repository hierarchy and reflected to issues with references, so both must stay in step.
- **Independent validation vs throughput:** no agent may define, implement, and approve the same feature; validation happens sequentially from a separate, low-context session.
- **Parallelism vs conflicts:** parallelize only independent modules/tasks, sequence dependencies, and resolve conflicts at the coordinator or after leaf results return.
- **Model cost vs quality:** cheap or free models are preferred only when the task output stays reliable; expensive models require comparison and approval, and verification is required when in doubt.
- **Strict writing vs forgiving reading:** wiki pages are written against a closed vocabulary and schema while consumers tolerate unknown keys and missing optional fields.

# State of this wiki

- This repository root is the OKF v0.3 bundle root: [index.md](index.md) holds bundle metadata, [overview.md](overview.md) is this synthesis, and [log.md](log.md) records updates newest first.
- Every directory has an `index.md`; concept pages use the llm-wiki codebase-profile vocabulary (`Reference` with `categories: [References]`, plus this `Synthesis` page with `categories: [Overview]`).
- `README.md`, `AGENTS.md`, and each `SKILL.md` are non-concept files without `type`; skill frontmatter conforms to the Agent Skills `skills-ref` validator.
- No `verified` events are recorded: pages are generated artifacts (`generated.by` names the generating actor), and no separate immutable raw-source or code-evidence layer exists in this repository.
- Schema conventions and operations live in [AGENTS.md](AGENTS.md) and [Documentation standards](docs/standards.md); the file map and setup detail moved out of the README into [Repository reference](docs/reference.md).

# Next questions and gaps

- Per-stage agent profiles are created in the client (`~/.hermes/profiles/`) by the [agent-roster-sync skill](skills/agent-roster-sync/SKILL.md); the generic profile mapping is described in [Hermes harness configuration](harness/hermes.md) and real rosters are per-user state, not stored here.
- Model defaults per agent/task are not finalized; the spec currently records only the initial preference and selection thresholds.
- Personal (non-project) agents are out of scope of this repository; they live in an optional private companion repo.
- The official OKF validator and `skills-ref` are external tools; their setup and invocation are documented in [README.md](README.md), not bundled here.
- Raw-source consolidation has no in-repo raw corpus; it exists only as guidance in [Raw-source consolidation profile](skills/llm-wiki/references/raw-sources.md).

# Related

- [Documentation standards](docs/standards.md)
- [Wiki schema](skills/llm-wiki/references/schema.md)
- [Operations](skills/llm-wiki/references/operations.md)
