---
type: Playbook
title: Provisioning a Hermes install
description: "Replica-playbook: taking a fresh Hermes Agent install (any OS) to the same preferences, plugins, skills library, agents, per-profile config and cron jobs as another machine."
categories: [Synthesis]
tags: [setup, playbook, hermes, bootstrap, migration]
status: stable
generated: { by: "hermes/deepseek-flash", at: "2026-12-29T04:39:31Z" }
---

# Provisioning a Hermes install

How a fresh Hermes Agent install is brought to the same state as an existing one, using the [hermes-setup skill](../skills/hermes-setup/SKILL.md). The engine is public and machine-free; the preferences are data.

```mermaid
flowchart LR
  A["fresh Hermes install (any OS)"] --> B["install skills + pin repos"]
  B --> C["setup_hermes.py --check"]
  C -->|drift| D["setup_hermes.py --apply"]
  D --> E["re-check: exit 0"]
  E --> F["manual: .env secrets, auth, hermes doctor"]
  G["existing machine: --capture"] --> H["agents/personal-setup.json (private repo)"]
  H --> C
```

## What is replicated

| Layer | Where it comes from | Notes |
| --- | --- | --- |
| Shared skills library policy | public baseline `assets/setup-defaults.json` | `skills.create_dir` + `external_dirs` on every profile, `skills opt-out`, leftover category folders pruned |
| Public skills | the repository (`skills/<name>`) | `hermes-setup`, `agentic-workflow`, `agent-roster-sync`, `llm-wiki`, `manager-watch` |
| General agent roster | [agent-roster-sync skill](../skills/agent-roster-sync/SKILL.md) + [general definitions](../agents/general-agents-definitions.md) | delegated to `sync_agents.py` |
| Root preferences | personal setup data `root.config` | e.g. model/provider, `display.busy_input_mode`, `agent.api_max_retries`, `skills.disabled` |
| Plugins | personal setup data `plugins` | root enabled/disabled lists through `hermes plugins enable/disable` |
| Per-profile config | `profile_defaults.config` + `profiles.<handle>.config` | profile config does not inherit the root config, so shared values are set on every profile |
| Personal agents | personal repo definitions + personas | via roster sync when the companion repo is configured |
| Agents that live only in Hermes | `extra_profiles` | SOUL.md, roster meta, config, memory |
| Profile memory | `user_memory` + `profiles.<handle>.memory` | entries joined by `§`, `${HOME}` / `${HERMES_HOME}` placeholders |
| Cron jobs + their scripts | `cron` + `scripts` | missing jobs are created; differing jobs are reported, not rewritten |
| Env key names | `env_keys` | names only — values are never stored or copied |

Not replicated on purpose: `.env` secret values, OAuth tokens (`auth.json`), messaging channels/bot tokens, session history, the kanban database, live Manager watches (started per project on demand), and desktop theme/layout (export a profile with `hermes profile export` if needed).

## Fresh machine

1. Install Hermes and finish its own setup (`hermes setup` for model/provider, `hermes auth add …` for credentials). Secrets stay out of the repositories.
2. Clone the workflow repo (and the private companion repo on your own machines) and pin them in `agent-roster-sync.json` in the Hermes home:

   ```json
   {
     "general_repo": "<path to agentic-workflow>",
     "personal_repo": "<path to your companion repo, optional>",
     "general_repo_url": "<clone URL>",
     "personal_repo_url": "<clone URL, optional>"
   }
   ```

3. Copy `skills/hermes-setup` into the shared library (`<hermes-home>/skills/autonomous-ai-agents/hermes-setup`) so the engine can run before the library is wired.
4. `python3 <skill>/scripts/setup_hermes.py --check --hermes-home <root>` — read the plan.
5. `python3 <skill>/scripts/setup_hermes.py --apply --hermes-home <root>` — run in the background; the `hermes` CLI costs seconds per call and each new profile takes 1–2 minutes. Stage with `--only root`, `--only plugins`, `--only skills`, `--only roster`, `--only profiles`, `--only cron`, `--only env` when you want control.
6. Re-run `--check`; exit `0` means the machine matches. Enter the missing `.env` key names it lists, run `hermes doctor`, and send one one-shot message through an agent.

## Existing machine: recording preferences

- `setup_hermes.py --capture` reads the live machine into `<personal-repo>/agents/personal-setup.json`: root keys, plugins, profile defaults and deltas, memory entries, extra profiles, cron jobs and scripts, env key names. Machine paths become `${HOME}` / `${HERMES_HOME}` placeholders.
- Review the file (the script prints any absolute home path it could not template), commit it in the private repo, and the next machine picks it up.

## Pitfalls

- **Profiles do not inherit the root config.** A root-only `agent.api_max_retries` never reaches an agent; put shared values in `profile_defaults.config`.
- **`$HERMES_HOME` is profile-scoped inside a named-profile session.** Always pass `--hermes-home <root>`.
- **New profiles arrive with seeded bundled skills.** The `skills` section mounts the shared library and prunes them; re-run `--only skills` after the roster creates profiles.
- **Cron jobs are created, never silently edited.** A differing job is reported with the `cron edit` hint.
- **Machine-specific servers** (an MCP server pointing at a desktop app) may need manual setup on another OS; unresolved placeholders are skipped instead of written.
- **Secrets are never stored:** `env_keys` holds names only.

## Related

- [hermes-setup skill](../skills/hermes-setup/SKILL.md)
- [Hermes harness configuration](../harness/hermes.md)
- [agent-roster-sync skill](../skills/agent-roster-sync/SKILL.md)
- [Repository reference](reference.md)
