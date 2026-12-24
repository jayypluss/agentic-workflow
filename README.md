# agentic-workflow

Reusable AI development workflow specifications — the process layer any project can adopt, independent of its stack — with the agent definitions it drives, the client harness setup that turns them into working agents, and the skills that package and synchronize the whole system.

This repository is packaged as [Agent Skills](https://agentskills.io/specification): `skills/agentic-workflow/SKILL.md` holds the process-layer skill, `skills/agent-roster-sync/SKILL.md` holds the skill that creates missing Hermes agents and updates existing ones from the agent definitions, `skills/llm-wiki/SKILL.md` holds the skill for building OKF v0.3 wikis from raw sources (clippings, articles, notes, transcripts, datasets) or from a codebase, and `skills/manager-watch/SKILL.md` holds the Manager watch skill (one recurring watch per project/repo that reports stuck, overlapping or token-wasting work). Each skill directory name matches its skill `name`, so any skills-compatible agent can import any of them directly.

This repository is also an [Open Knowledge Format (OKF) v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) bundle maintained with the principles in [`skills/llm-wiki/SKILL.md`](skills/llm-wiki/SKILL.md): [`index.md`](index.md) is the bundle index, [`overview.md`](overview.md) is the current synthesis, [`log.md`](log.md) records updates, and every directory has its own `index.md`. Concept files carry `type` frontmatter. `README.md`, `AGENTS.md`, and `SKILL.md` intentionally keep no `type` field, which OKF treats as non-concept files; skills must instead conform to the Agent Skills validator.

## Contents

| Path | What it holds |
| --- | --- |
| [`index.md`](index.md) | OKF bundle index: version metadata, overview, top-level directories, and README link. |
| [`overview.md`](overview.md) | Current synthesis of the bundle: thesis, corpus coverage, key tensions, wiki state, and next questions/gaps. |
| [`log.md`](log.md) | Chronological wiki update log, newest first. |
| [`AGENTS.md`](AGENTS.md) | Repository instructions and the LLM wiki schema (layers, closed vocabulary, frontmatter, links, operations). |
| [`docs/standards.md`](docs/standards.md) | Documentation standards: OKF v0.3 bundle conventions, Obsidian-ready links, and skills-ref requirements. |
| [`skills/agentic-workflow/SKILL.md`](skills/agentic-workflow/SKILL.md) | Skill entry point: frontmatter plus the operational guide (when to use, techniques, seven-stage loop, agent roster, procedure, pitfalls, verification). |
| [`skills/agentic-workflow/references/ai-workflow-loops.md`](skills/agentic-workflow/references/ai-workflow-loops.md) | Full workflow specification: techniques (SDD, BDD, modular/DDD, multi-agent, TDD, CI quality gates), the seven-stage development workflow, the agent roster, model-selection guidance, hierarchical orchestration, and context engineering. Loaded on demand. |
| [`agents/general-agents-definitions.md`](agents/general-agents-definitions.md) | General agent definitions: **Generalists** (Quick Chatter), **Specialists** (Dev Guru, Hermes Configurator, Personal Organizer, Web Searcher, Writing Assistant) and the **Dev Loop** (project kickoff and runner, Orchestrator, Product Owner, Planner, Architect, Backend, Documentarian, Frontend, DevOps, Reviewer, QA, Manager). |
| [`harness/hermes.md`](harness/hermes.md) | Hermes client harness setup: profiles as agents, the shared skills library, and the agent roster table the sync script keeps current. |
| [`skills/agent-roster-sync/SKILL.md`](skills/agent-roster-sync/SKILL.md) | Skill entry point for syncing Hermes agents both ways with the agent definitions: forward (create missing, update drifted) and reverse `--push` (reflect Hermes agents into the definitions), with change history, drift detection, procedure, pitfalls, and verification. |
| [`skills/agent-roster-sync/assets/personas.json`](skills/agent-roster-sync/assets/personas.json) | Per-agent persona assets for the general agents: roster summary, custom instructions appended after Role, standards-awareness flag, and rules profile. |
| [`skills/agent-roster-sync/scripts/sync_agents.py`](skills/agent-roster-sync/scripts/sync_agents.py) | Two-way sync script for the Hermes agent roster: definitions parser, git-history reporter, profile creator/updater, and reverse `--push` (`--check`, `--dry-run`, `--only <handle>`, `--push`, `--update-existing`, optional `--personal-repo`). |
| [`skills/llm-wiki/SKILL.md`](skills/llm-wiki/SKILL.md) | Skill entry point for building and maintaining an Obsidian-ready, OpenWiki-shaped, OKF v0.3 markdown wiki from raw sources (raw-source consolidation profile) or source code (codebase profile with business rules and code-level provenance): generate, ingest, refresh, query, and lint. |
| [`skills/llm-wiki/references/schema.md`](skills/llm-wiki/references/schema.md) | Shared wiki schema: layers, OKF v0.3 frontmatter, paths, trust/lifecycle, extensions, Obsidian/OpenWiki shape, special files, and profile selection. |
| [`skills/llm-wiki/references/raw-sources.md`](skills/llm-wiki/references/raw-sources.md) | Raw-source consolidation profile: immutable `Raw/` layer, layout, closed type/category vocabulary, URL + raw-path provenance, ingest procedure, page templates, and `AGENTS.md` template. |
| [`skills/llm-wiki/references/codebase.md`](skills/llm-wiki/references/codebase.md) | Codebase profile: layout, closed type/category vocabulary, code evidence extensions, evidence hierarchy, business-rule mining, confidence labels, citation format, page templates, and `AGENTS.md` template. |
| [`skills/llm-wiki/references/operations.md`](skills/llm-wiki/references/operations.md) | Operations: init/generate, ingest, drift-aware refresh, query with trust reports, session checklist, full lint checklist for both profiles, optional OKF validation, failure mitigations, and scale guidance. |
| [`skills/manager-watch/SKILL.md`](skills/manager-watch/SKILL.md) | Manager watch skill: one recurring watch per project/repo, the check procedure (stuck, overlap/conflict, token spend, blocked-on-user), report format, schedule/block/close/answer rules, and pitfalls. |
| [`skills/manager-watch/scripts/manager_watch.py`](skills/manager-watch/scripts/manager_watch.py) | Watch controller (`start`, `next`, `block`, `close`, `status`) and read-only snapshot gatherer (kanban, cron, sessions and token spend, worktrees). |

## Install / import

Any Agent Skills-compatible client: copy or clone the `skills/agentic-workflow` directory to `<skills-dir>/agentic-workflow`.

```bash
git clone https://github.com/jayypluss/agentic-workflow.git
cp -r agentic-workflow/skills/agentic-workflow <skills-dir>/agentic-workflow
```

For the llm-wiki skill, copy `skills/llm-wiki` to `<skills-dir>/llm-wiki` instead. For the agent-roster-sync skill, copy `skills/agent-roster-sync` to `<skills-dir>/agent-roster-sync`.

Common skills directories:

| Client | Skills directory / command |
| --- | --- |
| Hermes Agent | `~/.hermes/skills/agentic-workflow` (or `hermes skills install <raw skills/agentic-workflow/SKILL.md URL>`) |
| Claude Code | `~/.claude/skills/agentic-workflow` |
| Codex / cross-runtime | `~/.agents/skills/agentic-workflow` |

## Adopt the Dev Loop

1. Import the skills (`agentic-workflow` for the process, `agent-roster-sync` to build the roster, `llm-wiki` for the project wiki).
2. Create the Hermes agent profiles from [`agents/general-agents-definitions.md`](agents/general-agents-definitions.md) with the roster-sync skill (`--check`, then apply); the profiles, the shared skills library mount and the Agents-view sections are described in [`harness/hermes.md`](harness/hermes.md).
3. Work through the seven-stage loop in [`skills/agentic-workflow/SKILL.md`](skills/agentic-workflow/SKILL.md): the Dev Loop agents are walled, each stage hands its deliverables to the next, and implementation is validated by QA and the Reviewer from separate contexts before integration.

Personal (non-project) agents are deliberately not part of this repository. The `agent-roster-sync` skill accepts an optional personal definitions repo — `--personal-repo PATH` or `$AGENTIC_WORKFLOW_PERSONAL_REPO`, holding `agents/personal-agents-definitions.md` and `agents/personal-agents-personas.json` — so a private companion repo can extend the same Hermes roster with a `Personal` section while the general definitions stay shareable.

Sibling repos (`personal-agentic-workflow`, `hermes-second-brain`) are clones under `C:/Users/Jay/Dev/jayypluss/<name>`, vaults under `C:/Users/Jay/Dev/jayypluss/obsidian/<name>`. If a clone is missing, clone it from `https://github.com/jayypluss/<name>.git` — all repos are private, so an anonymous request answers 404.

## Validation

Validate a skill against the open standard with the official [`skills-ref`](https://github.com/agentskills/agentskills/tree/main/skills-ref) reference validator (requires Python 3.11+).

### Setting up `skills-ref`

Install from the official reference repository — this provides the `skills-ref` command:

```bash
git clone https://github.com/agentskills/agentskills.git
cd agentskills/skills-ref
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
```

Alternatively, install the PyPI package (`pip install skills-ref`). Note that version 0.1.x of the PyPI package exposes the same subcommands under the CLI name `agentskills` instead of `skills-ref`:

```bash
python -m venv ~/.venvs/skills-ref
source ~/.venvs/skills-ref/bin/activate      # Windows: %USERPROFILE%\.venvs\skills-ref\Scripts\activate
pip install skills-ref
```

### Running the validator

Run from the repository root (the skill directory name must match the skill `name` in the frontmatter):

```bash
skills-ref validate ./skills/agentic-workflow
skills-ref validate ./skills/llm-wiki
skills-ref validate ./skills/agent-roster-sync
skills-ref validate ./skills/manager-watch
# PyPI package 0.1.x: agentskills validate ./skills/agentic-workflow
#                    agentskills validate ./skills/llm-wiki
#                    agentskills validate ./skills/agent-roster-sync
#                    agentskills validate ./skills/manager-watch
```

Passing `.` from inside `skills/agentic-workflow` fails with `Directory name '' must match skill name ...`; pass the skill directory path from the repository root or its parent instead.
