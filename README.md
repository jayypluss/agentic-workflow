# agentic-workflow

Reusable AI development workflow specifications — the process layer any project can adopt, independent of its stack — packaged with general agent definitions, the client harness setup that turns them into working agents, and the skills that synchronize the whole system.

- **Process layer:** [skills/agentic-workflow/SKILL.md](skills/agentic-workflow/SKILL.md) — SDD, BDD/TDD, modular architecture, multi-agent separation of duties, a seven-stage delivery loop, and context engineering.
- **Agents:** [agents/general-agents-definitions.md](agents/general-agents-definitions.md) — Generalists, Specialists (Dev Guru, Hermes Configurator, Personal Organizer, Web Searcher, Writing Assistant) and the walled Dev Loop (Kickoff, Runner, Orchestrator, Product Owner, Planner, Architect, Backend, Frontend, DevOps, Documentarian, Reviewer, QA, Manager).
- **Harness:** [harness/hermes.md](harness/hermes.md) — how those definitions become working Hermes profiles, the shared skills library, and Manager watches.
- **Roster sync:** [skills/agent-roster-sync/SKILL.md](skills/agent-roster-sync/SKILL.md) — creates missing agents and updates drifted ones from the definitions, both directions.
- **Wiki:** [skills/llm-wiki/SKILL.md](skills/llm-wiki/SKILL.md) — builds and maintains an Obsidian-ready, OpenWiki-shaped OKF v0.3 wiki from raw sources or from a codebase.
- **Watch:** [skills/manager-watch/SKILL.md](skills/manager-watch/SKILL.md) — one recurring Manager watch per project/repo, reporting stuck, overlapping or token-wasting work.
- **Setup:** [skills/hermes-setup/SKILL.md](skills/hermes-setup/SKILL.md) — replicates a Hermes install (preferences, plugins, skills library, agents, cron) from the public baseline plus an optional personal setup file. See [docs/setup.md](docs/setup.md).

Every skill directory name matches its skill `name`, so any Agent Skills-compatible client can import any of them directly. The repository is also an [Open Knowledge Format (OKF) v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md) bundle maintained with the principles in [skills/llm-wiki/SKILL.md](skills/llm-wiki/SKILL.md): [index.md](index.md) is the bundle index, [overview.md](overview.md) the current synthesis, [log.md](log.md) the update log, and [AGENTS.md](AGENTS.md) the schema the pages follow.

## Quick start

1. Clone and import the skills into your client's skills directory:

   ```bash
   git clone https://github.com/jayypluss/agentic-workflow.git
   cp -r agentic-workflow/skills/agentic-workflow <skills-dir>/agentic-workflow
   ```

   Copy [skills/agent-roster-sync](skills/agent-roster-sync/SKILL.md), [skills/hermes-setup](skills/hermes-setup/SKILL.md), [skills/llm-wiki](skills/llm-wiki/SKILL.md) and [skills/manager-watch](skills/manager-watch/SKILL.md) the same way.

2. Create the agents from the definitions with the roster-sync skill (`--check` first, then apply). Profiles, the shared skills library and the roster table are described in [harness/hermes.md](harness/hermes.md).

3. Work through the seven-stage loop in [skills/agentic-workflow/SKILL.md](skills/agentic-workflow/SKILL.md): the Dev Loop agents are walled, each stage hands its deliverables to the next, and implementation is validated by QA and the Reviewer from separate contexts before integration.

## Personal agents

Non-project agents are deliberately not part of this repository. Add your own in a private companion repo (`agents/personal-agents-definitions.md` and `agents/personal-agents-personas.json`) and point the sync at it with `--personal-repo PATH`, `$AGENTIC_WORKFLOW_PERSONAL_REPO`, or `agent-roster-sync.json` in your Hermes home; the sync merges it into the same roster under a `Personal` section and routes reverse pushes back to the repo that owns each agent. Without a companion repo the sync covers the general definitions alone — details and the resolution order are in [docs/reference.md](docs/reference.md#personal-companion-repo).

## Validate the skills

```bash
skills-ref validate ./skills/agentic-workflow
skills-ref validate ./skills/agent-roster-sync
skills-ref validate ./skills/llm-wiki
skills-ref validate ./skills/manager-watch
```

[skills-ref](https://github.com/agentskills/agentskills/tree/main/skills-ref) is the official Agent Skills validator; install and PyPI naming notes are in [docs/reference.md](docs/reference.md#validation).

## Documentation

| Path | What it holds |
| --- | --- |
| [docs/setup.md](docs/setup.md) | Playbook: provisioning a fresh Hermes install on any OS from the baseline plus your own setup data. |
| [docs/reference.md](docs/reference.md) | Full file map, client skills directories, install commands, companion repo contract, validator setup. |
| [docs/standards.md](docs/standards.md) | Documentation standards: OKF v0.3 bundle conventions, Obsidian-ready links, skills-ref requirements. |
| [overview.md](overview.md) | Current synthesis of the bundle: thesis, coverage, key tensions, gaps. |
| [AGENTS.md](AGENTS.md) | Repository instructions and the LLM wiki schema. |
| [log.md](log.md) | Chronological update log, newest first. |
