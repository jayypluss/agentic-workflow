---
type: Reference
title: Hermes
description: Hermes client harness setup for the agent roster covering profiles, the shared skills library, and the roster table.
categories: [References]
tags: [hermes, harness, configuration, profiles, skills]
status: stable
generated: { by: "hermes/deepseek-flash", at: "2026-12-22T02:30:00Z" }
---

# Hermes

How the agent definitions in [general agents definitions](../agents/general-agents-definitions.md) become working agents in **Hermes Agent**. The [agent-roster-sync skill](../skills/agent-roster-sync/SKILL.md) and its [script](../skills/agent-roster-sync/scripts/sync_agents.py) do the sync; this page records the client wiring it assumes.

### Profiles as agents

- One Hermes profile per agent: `$HERMES_HOME/profiles/<handle>/` (Windows default `%LOCALAPPDATA%\hermes`, POSIX `~/.hermes`), with `SOUL.md` (identity, Role from the definition, persona extras, the Dev Loop blocks, working rules) and `profile.yaml` (description plus `ui_meta.hermes-bots` title/section for the Desktop/Webapp **Agents** view).
- Sections come from the definitions: `### Generalists` → `generalists` / `Generalists`, `### Specialists` → `specialists` / `Specialists`, `### Dev Loop` → `dev-loop` / `Dev Loop`. A personal companion repo's definitions map to `personal` / `Personal`.
- Create or refresh the roster with the sync skill: `python3 skills/agent-roster-sync/scripts/sync_agents.py --check`, then the same command without `--check` (add `--only <handle>` to scope a single agent, `--personal-repo PATH` or `$AGENTIC_WORKFLOW_PERSONAL_REPO` for a private companion repo). Repo locations and clone URLs can be pinned in `agent-roster-sync.json` in the Hermes home instead of on every command line — see [Repository reference](../docs/reference.md#personal-companion-repo). `hermes profile list` then shows one profile per handle.
- Each profile's model/provider is ordinary Hermes configuration (`hermes -p <handle> config set model.default …`), not part of these definitions.

### Shared skills library (recommended)

Keep one skills library and mount it on every profile instead of letting `hermes profile create` seed a private copy per profile:

```bash
# $SHARED is the library directory, e.g. $HERMES_HOME/skills (POSIX) or C:/Users/<you>/AppData/Local/hermes/skills (Windows)
hermes -p <profile> config set skills.create_dir "$SHARED"
hermes -p <profile> config set skills.external_dirs "[\"$SHARED\"]"
hermes -p <profile> skills opt-out      # stops `hermes update` re-seeding stale bundled copies
hermes -p <profile> skills list         # the imported skills show enabled, source create_dir
```

- Precedence: project → local → `create_dir` → `external_dirs`; a same-named local copy inside `profiles/<handle>/skills/` shadows the shared one.
- New skills created by any agent (`skill_manage`) land in the shared library; hub installs and per-profile curator metadata stay in `profiles/<handle>/skills/`, so keep that folder free of skill directories.
- Import the four skills from this repo into the shared library (`skills/agentic-workflow`, `skills/agent-roster-sync`, `skills/llm-wiki`, `skills/manager-watch`) so every profile sees them.

### Agent roster

The roster table below mirrors [general agents definitions](../agents/general-agents-definitions.md) and is refreshed by the sync script's reverse push. Real rosters add a `Personal` section from an optional personal companion repo; personal definitions are not kept here.

| Section | Agent | Handle / profile | Owns |
| --- | --- | --- | --- |
| Generalists | Quick Chatter | `@quick-chatter` | Quick or simple questions |
| Specialists | Dev Guru | `@dev-guru` | Engineering standards, architecture guidance, code reviews |
| Specialists | Hermes Configurator | `@hermes-configurator` | Hermes settings, configs, preferences and integrations |
| Specialists | Personal Organizer | `@personal-organizer` | Saved items, calendar, email, service connections, second brain |
| Specialists | Web Searcher | `@web-searcher` | Web research and scraping, filed into the knowledge base |
| Specialists | Writing Assistant | `@writing-assistant` | Articles — reference checks and updates, drafting, revision, proofreading |
| Dev Loop | Project Kickoff-er | `@project-kickoffer` | New project initial context, dir, git, knowledge-base entry |
| Dev Loop | Projects Runner | `@projects-runner` | Local run context — what is missing and running the app |
| Dev Loop | Orchestrator | `@orchestrator` | Task/context coordination and routing across agents |
| Dev Loop | Product Owner | `@product-owner` | Requirements, PRD, user stories with acceptance criteria |
| Dev Loop | Planner | `@planner` | Task decomposition, dependencies, build order, definition of done |
| Dev Loop | Architect | `@architect` | System shape, boundaries, data model, API contracts, decisions |
| Dev Loop | Backend | `@backend` | Server side — APIs, business logic, persistence, integrations; server-side standards |
| Dev Loop | Documentarian | `@documentarian` | Documentation hierarchy, guides, reference, release notes, diagrams |
| Dev Loop | Frontend | `@frontend` | Client side — screens, state management, API integration; client/web standards |
| Dev Loop | DevOps | `@devops` | CI/CD, quality gates, environments, deployment artifacts, monitoring |
| Dev Loop | Reviewer | `@reviewer` | Independent review — quality, security, architecture compliance |
| Dev Loop | QA | `@qa` | BDD scenarios, automated tests, evidence, reproducible findings |
| Dev Loop | Manager | `@manager` | Standing 30-minute watch per project/repo — stuck work, overlap/conflict risk, token spend, blockers |

The Dev Loop is walled: every `dev-loop` profile's `SOUL.md` carries a `## Dev Loop team` block (co-operate only with Dev Loop agents) and the standards-awareness profiles carry the `## Dev Loop standards awareness` map — `@backend` owns server/platform standards, `@frontend` client/web standards, `@devops` delivery standards. `@dev-guru` remains a Specialist outside the loop.

### Manager watches

- One watch per project/repo is one recurring cron job in the `manager` profile (`manager-<repo-slug>`, schedule `every 30m`, continuity via `context_from: [self]`, `workdir` = repo, `deliver: inbox`, skill `manager-watch` attached). The first check is 30 minutes after the big task starts.
- Agents start, re-arm, block or close a watch with the `manager-watch` skill's script (`start`, `next`, `block`, `close`, `status`); the check itself pauses its own watch when blocked on the user, or closes it when the project's work is done for now.
- Continuity is the watch's memory: each fire sees the job's own previous report, so the same Manager thread continues check after check. Inbox delivery makes every report continuable — the user answers in that thread and the Manager resumes the watch 30 minutes later.
- The `manager` profile sets `cron.allow_agent_scheduling: true` so a cron-run check keeps the `cronjob` toolset (the loop-prevention gate is lifted for the Manager's own watch management).

### Provisioning a new machine

- The [hermes-setup skill](../skills/hermes-setup/SKILL.md) reproduces this page's wiring on a fresh Hermes install of any OS: shared skills library (`skills.create_dir` / `external_dirs`, opt-out, prune), the roster through the sync script, root and per-profile config, plugins, profile memory, extra profiles, cron jobs and env key checks. `--check` reports drift, `--apply` writes it through the `hermes` CLI, `--capture` records the live machine into a personal setup file.
- Step-by-step procedure and what is (and is not) replicated: [Provisioning a Hermes install](../docs/setup.md).

## Related

- [AI workflow loops](../skills/agentic-workflow/references/ai-workflow-loops.md)
- [Documentation standards](../docs/standards.md)
- [agent-roster-sync skill](../skills/agent-roster-sync/SKILL.md)
