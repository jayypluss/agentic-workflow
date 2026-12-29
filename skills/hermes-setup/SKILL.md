---
name: hermes-setup
description: Provision a Hermes Agent install from the public agentic-workflow baseline plus an optional personal setup file — root config, plugins, shared skills library, the agent roster, per-profile config and memory, cron jobs and env key checks — with check, apply and capture modes. Use on a fresh machine or new OS, when adopting this workflow into an existing Hermes, or when replicating preference changes.
metadata:
  author: "jayypluss"
  version: "1.1.0"
---

# Hermes Setup

Reproduces a working Hermes Agent setup from two data files: the **public baseline** (`assets/setup-defaults.json` in this skill — shared skills library policy and the public skills to import) and an optional **personal setup file** (`<personal-repo>/agents/personal-setup.json` — root preferences, plugins, per-profile config and memory, extra profiles, cron jobs, env key names). The machine-local paths and clone URLs come from the same `agent-roster-sync.json` config the roster sync uses, so nothing user-specific lives in this repository.

Script: [`scripts/setup_hermes.py`](scripts/setup_hermes.py). Data: [`assets/setup-defaults.json`](assets/setup-defaults.json) and the personal repo's data file. The roster itself is created by the [agent-roster-sync skill](../agent-roster-sync/SKILL.md); this skill calls it.

```mermaid
flowchart LR
  Fresh["fresh Hermes install (any OS)"] --> Setup["setup_hermes.py\n--check / --apply / --capture"]
  Setup --> Base["public baseline\nskills/hermes-setup/assets/setup-defaults.json"]
  Setup --> Personal["personal data\nagents/personal-setup.json"]
  Setup --> Roster["agent-roster-sync\nsync_agents.py (roster)"]
  Setup --> CLI["hermes CLI\nconfig set / plugins / profile / cron"]
  Capture["--capture: read this machine"] --> Personal
```

## When to Use

- A fresh Hermes install (new machine, new OS, wiped home) must end up with the same preferences, plugins, skills library, agents, per-profile config and cron jobs.
- The user asks to "set up Hermes like my other machine", "replicate my Hermes setup", "provision a new laptop", or "capture my current prefs".
- A preference changed and should be recorded for the next machine: `--capture` rewrites the personal setup file from the live machine.
- Don't use for: one-off option changes (use `hermes config set`), or creating a single ad-hoc agent (use the roster-sync skill).

## Package layout

| Path | Role |
| --- | --- |
| [`SKILL.md`](SKILL.md) | This guide: data model, procedure, pitfalls, verification. |
| [`scripts/setup_hermes.py`](scripts/setup_hermes.py) | Engine: `--check` (drift report, exit 2), `--apply` (writes through the `hermes` CLI), `--capture` (reads the live machine into the personal data file). |
| [`assets/setup-defaults.json`](assets/setup-defaults.json) | Public baseline: shared-library policy, the public skills to import, and the key lists `--capture` reads (`root_keys`, `profile_keys`). |
| [`references/repo-split.md`](../agent-roster-sync/references/repo-split.md) | How the shareable and personal halves are separated (roster-sync reference). |

## Data model

`agents/personal-setup.json` (private repo, committed; never contains secret values):

```json
{
  "version": 1,
  "vars": { "PROJECTS_DIR": "${HOME}/projects" },
  "root": { "config": { "model.default": "...", "display.busy_input_mode": "steer" } },
  "user_memory": ["entry one", "entry two"],
  "plugins": { "enabled": ["obsidian"], "disabled": [] },
  "skills": { "import": { "cv-adapter": { "source": "skills/cv-adapter", "category": "productivity" } } },
  "profile_defaults": { "config": { "model.default": "...", "skills.create_dir": "${HERMES_HOME}/skills" } },
  "profiles": { "manager": { "config": { "cron.allow_agent_scheduling": true }, "memory": ["..."] } },
  "extra_profiles": { "hermes-logger": { "description": "...", "title": "...", "section_id": "hermes", "section_name": "Hermes", "soul": "...", "config": {}, "memory": [] } },
  "cron": { "hermes-logger": [ { "name": "...", "schedule": "5 7 * * *", "prompt": "...", "skills": ["hermes-activity-log"], "deliver": "local", "workdir": "${HOME}/vault", "timezone": "America/Sao_Paulo" } ] },
  "scripts": { "profiles/hermes-configurator/scripts/job.py": "..." },
  "env_keys": ["DEEPSEEK_API_KEY"]
}
```

- **Placeholders:** strings use `${HERMES_HOME}` (resolved home) and `${HOME}` (user home), plus any key in `vars`; `--var KEY=VALUE` overrides for one run. An unresolved placeholder skips the item and says so — a literal `${...}` is never written.
- **Sections:** `root` (root config keys, shared `memories/USER.md`), `plugins` (root enabled/disabled lists), `skills` (public + personal skill imports and the per-profile shared-library wiring), `roster` (delegates to `sync_agents.py`), `profiles` (per-profile config keys, `MEMORY.md` entries, extra profiles), `cron` (job definitions and their scripts), `env` (`.env` key names only).
- **Root vs profile config:** a profile's `config.yaml` does not inherit the root `config.yaml` — a setting such as `agent.api_max_retries` only reaches agents if it is in `profile_defaults.config` (or a profile entry). `--capture` records values present in at least 80% of roster profiles as `profile_defaults`, and every deviation as a per-profile delta.

## Procedure

### Fresh machine (or new OS)

1. **Install Hermes and finish its own wizard.** `hermes --version`, then `hermes setup` for the model/provider and credentials (`hermes auth add …` for OAuth pools). Secrets are never stored in the repos.
2. **Clone the repos and pin them.** On this machine the personal layer is the companion repo; the engine finds both through `--repo` / `--personal-repo`, the `AGENTIC_WORKFLOW_*` env vars, or `agent-roster-sync.json` in the Hermes home (`general_repo`, `personal_repo`, `general_repo_url`, `personal_repo_url`).
3. **Import this skill into the shared library** (`cp -r agentic-workflow/skills/hermes-setup <hermes-home>/skills/autonomous-ai-agents/hermes-setup`) — the shared-library section installs the rest.
4. **See the plan.** `python3 <skill>/scripts/setup_hermes.py --check --hermes-home <root>` — lists every `~ change`, `+ create`, `= ok`, `! skip`, `? check` item; exit code `2` means there is work.
5. **Apply.** `python3 <skill>/scripts/setup_hermes.py --apply --hermes-home <root>`. Run it in the background: every `hermes` CLI call costs seconds and profile creation 1–2 minutes each. Stage it with `--only` when you want control: `--only root --only plugins --only skills`, then `--only roster`, then `--only profiles --only cron --only env`.
6. **Re-check.** Exit `0` means the machine matches the setup; remaining items are usually pre-existing roster drift or missing env key names.
7. **Finish manually:** each missing `.env` key name, `hermes doctor`, a one-shot chat through one agent to confirm the profile loads its persona and the shared skills.

### Existing machine (capture workflow)

- `python3 <skill>/scripts/setup_hermes.py --capture` rewrites `<personal-repo>/agents/personal-setup.json` from the live machine: root keys, plugins, per-profile config deltas, memory entries, extra profiles (SOUL.md + roster meta), cron jobs and the scripts they run, env key names. Paths become `${HOME}` / `${HERMES_HOME}` placeholders.
- Read the result before committing (the script prints any absolute home path it could not template). Commit in the private repo; the next machine applies it.
- **Re-capture after an `--apply` changed something**, then check again before committing: profile defaults and per-profile deltas are recomputed from the live files, so the captured file then records the settled state and a second `--apply` is a no-op.

## Pitfalls

- **The `hermes` CLI is slow per call** (several seconds even for `config get`); that is why `--check` and `--capture` read config files directly and only `--apply` invokes the CLI — and only for drifted keys. Never add a `hermes config get` loop per key or profile.
- **`$HERMES_HOME` inside a profile session is the profile directory.** Pass `--hermes-home <root>` (the folder holding `profiles/`) on every run, or the engine looks for `profiles/` under a profile folder.
- **A new profile does not share the skills library until the `skills` section ran.** `hermes profile create` seeds a private copy of bundled skills; the engine sets `skills.create_dir` / `skills.external_dirs`, runs `skills opt-out --remove --yes`, and prunes leftover category folders that hold no `SKILL.md`. After creating new roster profiles, re-run `--only skills`.
- **Existing cron jobs are never edited automatically.** Missing jobs are created; a job whose schedule/prompt/workdir/skills differ is reported with the `hermes -p <profile> cron edit` hint so a live job is not rewritten under a running watch.
- **Servers/tools with machine-specific paths** (an MCP server pointing at a desktop app, a local binary) are captured with placeholders but may need manual setup on a different OS; the engine skips items whose placeholders cannot be resolved instead of writing a broken path.
- **Secrets are never stored.** `env_keys` holds names only; `--check` prints the names that are missing from `.env`. Never write values there or in the personal setup file.
- **Roster drift stays visible.** The `roster` section delegates to `sync_agents.py`; a full `--apply` syncs the whole roster forward. When unrelated pre-existing drift exists, leave `roster` out (`--only` the other sections) and report the drift instead of silently absorbing it.
- **Windows paths.** Compose paths with forward slashes (`${HERMES_HOME}/skills` resolves that way); the engine invokes `hermes` through `cmd /c` on Windows and clears profile-session `HERMES_*` variables before each call.
- **First run on a bare home initialises Hermes.** With an empty `HERMES_HOME`, the first `hermes` CLI call provisions a fresh install environment inside it (slow, looks like a hang); normal on a new machine. A throwaway-home smoke test therefore leaves a provisioned venv in the temp dir and `TemporaryDirectory` cleanup can fail on an in-use `.pyd` — point the smoke test at a scratch directory (or pass `ignore_cleanup_errors=True`) rather than expecting a clean cleanup.
- **"skill differs from source" does not mean the repo is newer.** The live shared library is edited in place by skill runs (`skill_manage`), so an installed personal skill is often ahead of its mirror in the repo. Before `--apply` copies anything, refresh the repo mirror from the live library (keeping the repo's bundle `index.md` files) or confirm the direction with `diff -rq --strip-trailing-cr --exclude=index.md <installed> <repo>` — otherwise `--apply` silently downgrades the installed skill.
- **CRLF from Python text-mode writes causes phantom drift.** On Windows, `Path.write_text` / `open(..., "w")` translate `\n` to `\r\n`; in an `eol=lf` repo, or when an installed copy is compared with the repo source by content hash, that alone reads as "differs from source". Emit LF files with `write_bytes(text.encode("utf-8"))` (or `newline=""`), normalise after bulk edits (`raw.replace(b"\r\n", b"\n")`), and compare with CRLF-insensitive normalisation.
- **Skip hidden entries under `profiles/`.** Hermes leaves hidden/tombstone directories there (a `.deleted/` folder holding old handles); enumerating profiles for capture or comparison must skip dot-directories or they show up as fake extra profiles.
- **`skills.disabled` is a real key with a noisy validator.** `hermes config get skills.disabled` prints a "not a recognized config key" warning, yet the list in `config.yaml` is what the skills loader reads; keep it in root/profile config and read it from the file, not from the CLI.

## Verification

- `--check` exits `0` after an `--apply` (ignore only the drift you deliberately left, e.g. a roster item not in `--only`).
- `hermes profile list` shows `default` plus one profile per definition handle, plus any `extra_profiles`.
- `hermes config get <key> --json` returns the captured root values; `hermes -p manager config get cron.allow_agent_scheduling` returns `true` when captured.
- `hermes -p <handle> skills list` shows the public skills (and personal ones) enabled with source `create_dir`, and `profiles/<handle>/skills/` holds no skill directories.
- The cron list of each profile with jobs shows the expected schedule, prompt and workdir (`hermes -p <profile> cron list --all`).
- `hermes doctor` reports a healthy install; one one-shot agent chat answers in character.
- After an `--apply`, `diff -rq <hermes-home>/skills/<category>/<skill> <repo>/skills/<skill>` is empty for every imported skill, and `--capture` followed by `--check` is a no-op (personal data and the live machine agree).

## Related

- [Setup playbook](../../docs/setup.md)
- [agent-roster-sync skill](../agent-roster-sync/SKILL.md)
- [Hermes harness configuration](../../harness/hermes.md)
- [Repository reference](../../docs/reference.md)
