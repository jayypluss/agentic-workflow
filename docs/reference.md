---
type: Reference
title: Repository reference
description: "Detailed file map, client install paths, validator setup, and the personal companion repo contract for this bundle."
categories: [References]
tags: [reference, install, validation, personal-companion, config]
status: stable
generated: { by: "hermes/deepseek-flash", at: "2026-12-29T04:39:31Z" }
---

# Repository reference

Detailed companion to the [README](../README.md): the complete file map, how to import the skills into a client, how to validate them, and the contract for the optional personal companion repo.

## File map

| Path | What it holds |
| --- | --- |
| [`index.md`](../index.md) | OKF bundle index: version metadata, overview, top-level directories, and README link. |
| [`overview.md`](../overview.md) | Current synthesis of the bundle: thesis, corpus coverage, key tensions, wiki state, and next questions/gaps. |
| [`log.md`](../log.md) | Chronological wiki update log, newest first. |
| [`AGENTS.md`](../AGENTS.md) | Repository instructions and the LLM wiki schema (layers, closed vocabulary, frontmatter, links, operations). |
| [`docs/standards.md`](standards.md) | Documentation standards: OKF v0.3 bundle conventions, Obsidian-ready links, and skills-ref requirements. |
| [`agents/general-agents-definitions.md`](../agents/general-agents-definitions.md) | General agent definitions: **Generalists** (Quick Chatter), **Specialists** (Dev Guru, Hermes Configurator, Personal Organizer, Web Searcher, Writing Assistant) and the **Dev Loop** (project kickoff and runner, Orchestrator, Product Owner, Planner, Architect, Backend, Documentarian, Frontend, DevOps, Reviewer, QA, Manager). |
| [`harness/hermes.md`](../harness/hermes.md) | Hermes client harness setup: profiles as agents, the shared skills library, the roster table the sync script keeps current, and Manager watches. |
| [`skills/agentic-workflow/SKILL.md`](../skills/agentic-workflow/SKILL.md) | Skill entry point: frontmatter plus the operational guide (when to use, techniques, seven-stage loop, agent roster, procedure, concurrent-PR integration branch, pitfalls, verification). |
| [`skills/agentic-workflow/references/ai-workflow-loops.md`](../skills/agentic-workflow/references/ai-workflow-loops.md) | Full workflow specification: techniques (SDD, BDD, modular/DDD, multi-agent, TDD, CI quality gates), the seven-stage development workflow, the agent roster, model-selection guidance, hierarchical orchestration, and context engineering. Loaded on demand. |
| [`skills/agent-roster-sync/SKILL.md`](../skills/agent-roster-sync/SKILL.md) | Skill entry point for syncing Hermes agents both ways with the agent definitions: forward (create missing, update drifted) and reverse `--push` (reflect Hermes agents into the definitions), with change history, drift detection, procedure, pitfalls, and verification. |
| [`skills/agent-roster-sync/scripts/sync_agents.py`](../skills/agent-roster-sync/scripts/sync_agents.py) | Two-way sync script for the Hermes agent roster: definitions parser, git-history reporter, profile creator/updater, and reverse `--push` (`--check`, `--dry-run`, `--only <handle>`, `--push`, `--update-existing`, `--config PATH`, optional `--personal-repo`). Holds no user paths or URLs. |
| [`skills/agent-roster-sync/assets/personas.json`](../skills/agent-roster-sync/assets/personas.json) | Per-agent persona assets for the general agents: roster summary, custom instructions appended after Role, standards-awareness flag, and rules profile. |
| [`skills/agent-roster-sync/assets/blocks.json`](../skills/agent-roster-sync/assets/blocks.json) | Shared `SOUL.md` blocks as data: working rules, the compact rules profile, the Dev Loop team wall block, and the Dev Loop standards-awareness map. |
| [`skills/agent-roster-sync/references/repo-split.md`](../skills/agent-roster-sync/references/repo-split.md) | Splitting or re-partitioning the definitions into a shareable general repo plus a private personal companion repo: what goes where, order of operations, state migration, verification. |
| [`skills/hermes-setup/SKILL.md`](../skills/hermes-setup/SKILL.md) | Skill entry point for provisioning a Hermes install from the public baseline plus an optional personal setup file: data model, procedure, pitfalls, verification. |
| [`skills/hermes-setup/scripts/setup_hermes.py`](../skills/hermes-setup/scripts/setup_hermes.py) | Setup engine: `--check` drift report, `--apply` through the `hermes` CLI, `--capture` from the live machine, `--only <section>`, `--var KEY=VALUE`. |
| [`skills/hermes-setup/assets/setup-defaults.json`](../skills/hermes-setup/assets/setup-defaults.json) | Public setup baseline: shared skills library policy, the public skills to import with categories, and the capture key lists. |
| [`docs/setup.md`](setup.md) | Playbook: provisioning a fresh Hermes install on any OS from the baseline plus personal setup data. |
| [`skills/llm-wiki/SKILL.md`](../skills/llm-wiki/SKILL.md) | Skill entry point for building and maintaining an Obsidian-ready, OpenWiki-shaped, OKF v0.3 markdown wiki from raw sources (raw-source consolidation profile) or source code (codebase profile with business rules and code-level provenance): generate, ingest, refresh, query, and lint. |
| [`skills/llm-wiki/references/schema.md`](../skills/llm-wiki/references/schema.md) | Shared wiki schema: layers, OKF v0.3 frontmatter, paths, trust/lifecycle, extensions, Obsidian/OpenWiki shape, special files, and profile selection. |
| [`skills/llm-wiki/references/raw-sources.md`](../skills/llm-wiki/references/raw-sources.md) | Raw-source consolidation profile: immutable `Raw/` layer, layout, closed type/category vocabulary, URL + raw-path provenance, ingest procedure, page templates, and `AGENTS.md` template. |
| [`skills/llm-wiki/references/codebase.md`](../skills/llm-wiki/references/codebase.md) | Codebase profile: layout, closed type/category vocabulary, code evidence extensions, evidence hierarchy, business-rule mining, confidence labels, citation format, page templates, and `AGENTS.md` template. |
| [`skills/llm-wiki/references/operations.md`](../skills/llm-wiki/references/operations.md) | Operations: init/generate, ingest, drift-aware refresh, query with trust reports, session checklist, full lint checklist for both profiles, optional OKF validation, failure mitigations, and scale guidance. |
| [`skills/manager-watch/SKILL.md`](../skills/manager-watch/SKILL.md) | Manager watch skill: one recurring watch per project/repo, the check procedure (stuck, overlap/conflict, token spend, blocked-on-user), report format, schedule/block/close/answer rules, and pitfalls. |
| [`skills/manager-watch/scripts/manager_watch.py`](../skills/manager-watch/scripts/manager_watch.py) | Watch controller (`start`, `next`, `block`, `close`, `status`) and read-only snapshot gatherer (kanban, cron, sessions and token spend, worktrees). |

## Install / import

Any Agent Skills-compatible client: clone the repo and copy the skill directory you need into that client's skills directory (the directory name must match the skill's `name`).

```bash
git clone https://github.com/jayypluss/agentic-workflow.git
cp -r agentic-workflow/skills/agentic-workflow <skills-dir>/agentic-workflow
# same for: skills/agent-roster-sync, skills/llm-wiki, skills/manager-watch
```

| Client | Skills directory / command |
| --- | --- |
| Hermes Agent | `<hermes-home>/skills/<category>/<skill>` (or `hermes skills install <raw skills/<name>/SKILL.md URL>`) |
| Claude Code | `~/.claude/skills/<skill>` |
| Codex / cross-runtime | `~/.agents/skills/<skill>` |

## Personal companion repo

The definitions are split across two repos so the general layer stays shareable:

| Repo | Owns | Scope |
| --- | --- | --- |
| General definitions repo (this one) | `agents/general-agents-definitions.md`, `skills/agent-roster-sync/assets/personas.json` and `blocks.json`, `harness/hermes.md`, `log.md` | Every agent in the Generalists, Specialists and Dev Loop sections |
| Personal companion repo (optional, any repo of your own) | `agents/personal-agents-definitions.md`, `agents/personal-agents-personas.json`, `harness/hermes.md`, `log.md` | Every agent filed under the `personal` section |

`sync_agents.py` reads both, creates or updates one Hermes profile per handle, and routes a reverse `--push` / `--update-existing` back to the repo that owns each agent's section. Without a companion repo the sync covers the general definitions only; nothing in this repo needs to change to add one.

**Resolution order** (first hit wins, and a directory counts only when it holds the expected definitions file):

| Setting | Flags → env → config → discovery |
| --- | --- |
| General repo | `--repo` → `$AGENTIC_WORKFLOW_REPO` → `general_repo` → the repo the skill lives in → cwd or an ancestor → `~/agentic-workflow` |
| Personal repo | `--personal-repo` → `$AGENTIC_WORKFLOW_PERSONAL_REPO` → `personal_repo` → sibling `personal-agentic-workflow` next to the general repo → `~/personal-agentic-workflow` |

**Config file** — machine-local paths and clone URLs live in `agent-roster-sync.json`: `--config PATH`, `$AGENTIC_WORKFLOW_CONFIG`, or `<hermes-home>/agent-roster-sync.json` (also the Hermes root above `profiles/` when the home is a profile directory). Every key is optional.

```json
{
  "general_repo": "<path to your agentic-workflow checkout>",
  "personal_repo": "<path to your companion repo checkout, optional>",
  "general_repo_url": "<clone URL for the general repo>",
  "personal_repo_url": "<clone URL for the companion repo, optional>"
}
```

The script, the skills and these docs hold no workspace paths or repo URLs: pin them in that file (or the env vars) and the same skill works for any user, any machine.

## Validation

Validate a skill against the open standard with the official [`skills-ref`](https://github.com/agentskills/agentskills/tree/main/skills-ref) reference validator (requires Python 3.11+).

```bash
git clone https://github.com/agentskills/agentskills.git
cd agentskills/skills-ref
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
```

Alternatively `pip install skills-ref` — version 0.1.x of the PyPI package exposes the same subcommands under the CLI name `agentskills` instead of `skills-ref`.

Run from the repository root (the skill directory name must match the skill `name` in the frontmatter):

```bash
skills-ref validate ./skills/agentic-workflow
skills-ref validate ./skills/agent-roster-sync
skills-ref validate ./skills/llm-wiki
skills-ref validate ./skills/manager-watch
# PyPI 0.1.x: agentskills validate ./skills/agentic-workflow
```

Passing `.` from inside `skills/agentic-workflow` fails with `Directory name '' must match skill name ...`; pass the skill directory path from the repository root or its parent instead.

## Related

- [README](../README.md)
- [Documentation standards](standards.md)
- [General agents definitions](../agents/general-agents-definitions.md)
- [Hermes harness configuration](../harness/hermes.md)
