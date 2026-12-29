---
name: agent-roster-sync
description: Create missing Hermes agents and update existing ones from the agent definitions. Parses agents/general-agents-definitions.md in the general definitions repo and, when a personal companion repo is configured, agents/personal-agents-definitions.md in it, reports what changed in each repo's history since the last sync, creates missing profiles with hermes profile create, and rewrites only drifted SOUL.md persona and roster metadata. Use when asked to create the missing agents, update the agents, or sync the agent roster from the repos.
metadata:
  author: "jayypluss"
  version: "1.2.1"
---

# Agent Roster Sync

Turns the client-agnostic definitions in [general agents definitions](../../agents/general-agents-definitions.md) — plus, when a personal companion repo is configured, its `agents/personal-agents-definitions.md` — into a working Hermes agent roster, and keeps the roster in step as the definitions evolve. It works in both directions: forward (definitions → Hermes agents) and reverse (Hermes agents → definitions, so an agent created in Hermes is reflected back into the repo that owns its section).

Hermes Agent is the first client: each agent is a Hermes profile at `$HERMES_HOME/profiles/<handle>/` (Windows default `%LOCALAPPDATA%\hermes`, POSIX `~/.hermes`), with its own `SOUL.md` persona and `profile.yaml` roster metadata. The harness record lives in [Hermes harness configuration](../../harness/hermes.md).

```mermaid
flowchart LR
  General["general repo: agents/general-agents-definitions.md"] --> Parser["sync_agents.py parses definitions"]
  Personal["personal repo (optional): agents/personal-agents-definitions.md"] --> Parser
  Parser --> Check["--check: repo history + drift report"]
  Check --> Sync["forward: create missing / update drifted"]
  Sync --> Profiles["$HERMES_HOME/profiles/<handle>/"]
  Sync --> State["$HERMES_HOME/state/agent-roster-sync.json"]
  Profiles --> AgentsView["Desktop/Webapp Agents view"]
  Profiles --> Push["--push: reverse sync"]
  Push --> General
  Push --> Personal
  Push --> Personas["personas.json + personal-agents-personas.json"]
  Push --> Harness["harness/hermes.md + log.md"]
```

## When to Use

- The user asks to "create the missing agents", "update the agents", "sync the agents from the repo", or asks what changed in the agent definitions since last sync.
- The user asks for a new agent to be created for a job ("create a <role> agent that helps me with X"): it is a roster change — add the definition and persona entry to the repo, then run the forward sync with `--only <handle>`. A bare `hermes profile create` skips the definition, persona, roster metadata and the harness/log record.
- A commit changed `agents/*-definitions.md` and the Hermes roster must catch up.
- The user created or changed an agent in Hermes (Desktop or CLI) and wants it reflected in the repo: run the reverse sync (`--push`, see [Reverse sync](#reverse-sync-hermes--repo)).
- The user wants the definitions divided (or re-divided) into a shareable general repo and a private personal companion repo: follow [references/repo-split.md](references/repo-split.md).
- Don't use for: configuring models, providers or skills for agents (that is Hermes configuration), or adding a one-off profile unrelated to the definitions.

## Package layout

| Path | Role |
| --- | --- |
| [`SKILL.md`](SKILL.md) | This guide: source of truth, procedure, pitfalls, verification. |
| [`scripts/sync_agents.py`](scripts/sync_agents.py) | Two-way sync: definitions parser, git-history reporter, forward creator/updater, and reverse `--push` (Hermes agents → definitions). |
| [`assets/personas.json`](assets/personas.json) | Per-agent persona extras for the general agents: roster summary, custom instructions appended after Role, standards-awareness flag, rules profile. |
| [`assets/blocks.json`](assets/blocks.json) | Shared `SOUL.md` blocks as data: working rules, the compact rules profile, the Dev Loop team wall block and the Dev Loop standards-awareness map. |
| [`references/repo-split.md`](references/repo-split.md) | Splitting or re-partitioning the definitions into a shareable general repo plus a private personal companion repo: what goes where, order of operations, AGENTS.md constraint, state migration, verification. |

The **general definitions repo** is this repository: it owns `agents/general-agents-definitions.md` and the general persona assets in `assets/personas.json`. An optional **personal companion repo** (any repo, e.g. a private one) owns `agents/personal-agents-definitions.md` and `agents/personal-agents-personas.json`; it holds no copy of this skill. Without a personal repo the sync simply covers the general definitions only.

## Source of truth

- **Definitions.** Each `#### <Name> Agent` block gives **Name** (agent title), **Handle** (`@handle`, which becomes the Hermes profile name), and **Description** (the Role text, taken verbatim). The `###` group heading decides the Agents-view section: `Generalists` → `generalists`, `Specialists` → `specialists`, `Dev Loop` → `dev-loop`; the personal definitions file always maps to `personal` / `Personal`.
- **General repo.** Resolved in order: `--repo PATH`, `$AGENTIC_WORKFLOW_REPO`, the config file's `general_repo`, the repo this skill lives in, the current directory or an ancestor, then `~/agentic-workflow`. The error message names the config file and prints a clone command when `general_repo_url` is configured.
- **Personal repo (optional).** Resolved in order: `--personal-repo PATH`, `$AGENTIC_WORKFLOW_PERSONAL_REPO`, the config file's `personal_repo`, a sibling `personal-agentic-workflow` directory next to the general repo, then `~/personal-agentic-workflow`. A directory counts only when it holds `agents/personal-agents-definitions.md`. When none is found the script prints `personal repo: - (none: general definitions only)` and syncs the general definitions alone. Personal persona entries are read from that repo's `agents/personal-agents-personas.json`.
- **Config file (machine-local, outside the repos).** `agent-roster-sync.json` in the Hermes home (also the Hermes root above `profiles/` when the home is a profile directory), or `--config PATH`, or `$AGENTIC_WORKFLOW_CONFIG`. Every key is optional: `general_repo` and `personal_repo` (paths), `general_repo_url` and `personal_repo_url` (clone hints). The script itself holds no user paths or URLs — pin machine locations and remotes here, and everyone else's setup stays out of the repo. The first lines of the sync output print the config file in use and the resolved repos.
- **Hermes home.** `$HERMES_HOME`, or `--hermes-home PATH`. Agents are profiles under `profiles/<handle>/`. Inside a named-profile session `$HERMES_HOME` points at the profile directory itself (`.../profiles/<name>`), not the root — always pass `--hermes-home <root>` (the folder that contains `profiles/`) there, on `--check` and on the create run alike, or the script resolves `home/profiles/<handle>` and records its state file in the wrong place.

## Forward sync (definitions → Hermes)

1. **Check first.** From the repo root run `python3 skills/agent-roster-sync/scripts/sync_agents.py --check`.
   - Prints, per repo, the `git log` / `git diff --stat` of `agents/` since the commit recorded in `$HERMES_HOME/state/agent-roster-sync.json` (or notes a first sync), then one line per agent: `+ would create`, `~ would update (SOUL.md, profile.yaml)`, `= unchanged`.
   - Exit code `2` means changes exist, `0` means the roster is in sync.
   - Completion: the change report and per-agent plan are known.
2. **Dry run (optional).** Add `--dry-run` for the same report with no writes.
3. **Apply.** Run `python3 skills/agent-roster-sync/scripts/sync_agents.py` (optionally `--only <handle>` repeated).
   - Missing profiles are created with `hermes profile create <handle> --description "<summary>"`, then `SOUL.md` and roster metadata are written.
   - Existing agents have `SOUL.md` and/or `profile.yaml` rewritten only when they drifted; look keys chosen in the Agents view (`shape`, `color`, hidden state) are preserved, and `_ui_meta_revisions.hermes-bots` is bumped so the Agents view re-reads the metadata.
   - The state file advances to each repo's HEAD.
   - Completion: the final line reports `created= updated= unchanged= errors=` with `errors=0`.
4. **Mount the shared skills library on each newly created profile.** `hermes profile create` seeds a private copy of the bundled skills; a setup that keeps one shared library across profiles instead points every profile at it. For each created handle:
   ```bash
   # $SHARED is the shared skills library, e.g. $HERMES_HOME/skills on POSIX or C:/Users/<you>/AppData/Local/hermes/skills on Windows
   hermes -p <handle> config set skills.create_dir "$SHARED"
   hermes -p <handle> config set skills.external_dirs "[\"$SHARED\"]"
   printf 'y\n' | hermes -p <handle> skills opt-out --remove   # keeps the marker; asks "Confirm [y/N]"
   hermes -p <handle> skills list | grep <skill>   # must show enabled, source create_dir
   ```
   `opt-out --remove` deletes the unmodified seeded `SKILL.md` copies but leaves empty category folders holding only a `DESCRIPTION.md`; delete those folders too (never the hidden `.bundled_manifest` / `.hub` / `.curator_state` files) so `profiles/<handle>/skills/` ends up metadata-only, like the other profiles.
5. **Verify.** Run `hermes profile list` (one profile per handle, plus `default`), read back one or two `profiles/<handle>/profile.yaml` and `SOUL.md`, and confirm the sync state file's `repos` entries equal each repo's `git rev-parse HEAD`.
6. **Record and report.** Forward sync does **not** write the harness roster table or the log (only `--push` does): add the agent's row to the roster table in [Hermes harness configuration](../../harness/hermes.md) — and to the personal harness page when the companion repo keeps the full roster — and prepend an `**Update**` bullet to today's section in [log.md](../../log.md) yourself; refresh any counts that page quotes from the live system while you are there. Tell the user the repo changes since last sync, which agents were created/updated/unchanged, and anything left (agents without a persona asset, errors).

## What the forward sync generates

- **`SOUL.md`**: `# <Title>` + identity line + `## Role` taken verbatim from the repo definition + the agent's custom extras from [`assets/personas.json`](assets/personas.json) (or the personal repo's `agents/personal-agents-personas.json`) + `## Dev Loop team` (for every agent in the `dev-loop` section — the walled-team rule: Dev Loop agents co-operate only with other Dev Loop agents) + `## Dev Loop standards awareness` (when the persona sets `dev_standards: true` — currently `orchestrator`, `planner`, `architect`, `backend`, `frontend`, `devops`) + the shared rules block (`work`, or `compact` when the persona sets `rules: compact`; `personal` is accepted as an alias). The shared blocks come from [`assets/blocks.json`](assets/blocks.json) — edit that file to change the shared wording for every agent, not the script. Description edits in the repo flow into the agent's Role on the next sync.
- **`profile.yaml`**: `description` (one- or two-sentence summary from the persona assets, falling back to the first line of the definition), `description_auto: false`, and `ui_meta.hermes-bots` = `{title, shape: blobatar, created, sectionId, sectionName, ...preserved look keys}`. `_ui_meta_revisions.hermes-bots` is bumped on write.
- **State file**: `$HERMES_HOME/state/agent-roster-sync.json` = `{repo, last_commit, personal_repo, personal_last_commit, repos: {general: {path, last_commit}, personal: {path, last_commit}}, synced_at, agents}` — the record used for change history and drift detection. The flat `repo`/`last_commit` keys mirror the general repo for older readers; `personal_repo` is `null` when no companion repo is configured.

## Giving a new agent its working skill

A new agent with a real job usually needs a skill carrying its procedure (and any helper script), not just a persona. Author it before the profile exists:

- Put the skill in the skill library under its own category: `<skills-lib>/<category>/<skill>/SKILL.md` plus `references/`, `scripts/`, `templates/` as needed. A new category needs a `DESCRIPTION.md` beside its folders (`description: ...` frontmatter, like the sibling categories); `hermes skills list` then shows the skill as `local` / `enabled` with source `create_dir` for every profile that mounts the library.
- Test every script the skill ships against the user's real data before the agent exists (`python <skill>/scripts/<tool>.py <real file>`); a script that crashes on the real file gets baked into the agent's workflow.
- Name the skill in the persona's `extras` (first bullet: "Load and follow the `<skill>` skill for every … task") and record the skill's absolute path in `profiles/<handle>/memories/MEMORY.md` — the repo text stays path-free.
- Keep the profile memory to what the agent cannot discover: workspace roots it reads and writes, read-only source locations, what the user writes about, and where its skill lives.

## Reverse sync (Hermes → repo)

When an agent is created or changed in Hermes (Desktop **New agent**, `hermes profile create`, or an edited `SOUL.md` / `profile.yaml`) and should land in the repo:

1. **See what is missing or drifted.** `python3 skills/agent-roster-sync/scripts/sync_agents.py --check` now also lists Hermes agents with no definition (`run with --push to add`) and agents differing from their definition (`@handle (title, role, section, dev_loop, summary, extras, rules, dev_standards)`); exit code `2` means there is something to reflect.
2. **Preview.** `python3 skills/agent-roster-sync/scripts/sync_agents.py --push --dry-run` prints every definition it would add/update and writes nothing. Limit with `--only <handle>`.
3. **Push.** `python3 skills/agent-roster-sync/scripts/sync_agents.py --push` adds a `#### <Title> Agent` block for every Hermes profile that is not defined yet, and with `--update-existing` also rewrites the definitions of drifted agents (moving a block to the right file/group — and the right repo — when its section changed).
   - Each pushed agent goes to the repo that owns its section: `personal` → the personal repo's `agents/personal-agents-definitions.md` and `agents/personal-agents-personas.json`; any other section → the general repo's `agents/general-agents-definitions.md` and [`assets/personas.json`](assets/personas.json). A handle that moved scope is removed from the other repo's definitions and persona file.
   - A personal-section agent cannot be pushed without a personal repo configured: the script skips it with a `!` line naming `--personal-repo` / `$AGENTIC_WORKFLOW_PERSONAL_REPO`.
   - Each push writes the matching persona entry (`summary`, `rules`, `dev_standards`, `extras`) so a later forward sync reproduces the same `SOUL.md`; adds or refreshes the roster row in `harness/hermes.md` (general agents in the general repo's page, general and personal rows in the personal repo's page when it exists); prepends a `**Reverse sync**` bullet to the `log.md` of every repo it changed; and updates the state file.
   - Without `--update-existing`, drifted agents are reported only and nothing is overwritten.
   - Completion: the final line reports `added= updated= unchanged=` and `--push --check` exits `0`.
4. **Review and round-trip.** Review `git diff` on `agents/`, `harness/`, `log.md` and the persona asset in each touched repo, then run the forward check (`--check`): the pushed agents must show `= unchanged` (the definition + persona render to the same `SOUL.md` the agent has in Hermes). Commit when satisfied.

What the push extracts from a Hermes agent:

| Definition field | Source in the Hermes agent |
| --- | --- |
| Title (`**Name:**`, `#### <Title> Agent`) | `profile.yaml` `ui_meta.hermes-bots.title`, else `display_name`, else the handle title-cased. |
| Handle (`**Handle:**`) | Profile name. |
| Description (Role) | `SOUL.md` `## Role` section; when absent, `profile.yaml` `description`, else a `TODO:` placeholder to fill in. |
| Section / group | `profile.yaml` `ui_meta.hermes-bots.sectionId`/`sectionName`: `generalists` → `### Generalists`, `specialists` → `### Specialists`, `dev-loop` → `### Dev Loop` in the general repo's definitions file; `personal` → the personal repo's file (`### <sectionName>`, a new `### Personal` group when missing). Unfiled agents default to `### Generalists`. |
| Persona `summary` | `profile.yaml` `description`, else the first line of the Role. |
| Persona `extras` | Every custom `##` section of `SOUL.md` between `## Role` and the standard blocks (the generated `## Dev Loop team` and `## Dev Loop standards awareness` sections are recognized, not treated as extras). |
| Persona `rules` | `personal` when the `## Working rules` body is the personal rules block, else `work` (a custom rules block is kept as extras). |
| Persona `dev_standards` | `true` when `SOUL.md` carries the `## Dev Loop standards awareness` block. |

Notes: the `default` profile is never pushed (it is the main agent, not a workflow agent), and profile directories without `profile.yaml` and `SOUL.md` are ignored. A pushed definition is a proposal — edit the Role wording in the repo if the extracted text needs tightening, then run the forward sync so the agent's `SOUL.md` matches.

## Adding or changing an agent's persona

- When a repo gains an agent, or the user wants new behaviour for one, add or edit its entry in the persona asset that owns it — [`assets/personas.json`](assets/personas.json) for general agents, the personal repo's `agents/personal-agents-personas.json` for personal ones: `summary`, `rules` (`work`, or `compact` for the tighter rules block; `personal` is accepted as an alias for `compact`), `dev_standards` (boolean), and `extras` (markdown appended after Role). Do not restate the Role text there — it comes from the definitions. The general asset exists in two identical copies (repo and installed skill): write the identical text to both (`indent=2`, `ensure_ascii=False`, LF, trailing newline).
- The Dev Loop wall block (`dev_loop_team`) and the standards map (`dev_standards_awareness`) live in [`assets/blocks.json`](assets/blocks.json) and are applied from the section and the `dev_standards` flag — change them there, not per persona (and never in `scripts/sync_agents.py`). A Dev Loop agent's section (`dev-loop`) is what grants the wall block; reverse audit reports a `dev_loop` reason when the section and the block disagree. Adding a Dev Loop agent means extending the `dev_loop_team` list there too.
- An agent created without a persona asset still works (Role + shared rules only) and is listed under `no persona asset` in the script output.
- New sections are derived from the definitions' `###` group heading; personal-file agents always go to `Personal`.
- **Keep the repos path-free; put runtime locations in the agent's profile memory.** Definitions, persona extras and the harness page are repo docs — they must not name a user's folders or machines. Workspace/integration paths an agent needs at runtime go into `profiles/<handle>/memories/MEMORY.md` as plain entries joined by a lone `§` line (the memory tool's `ENTRY_DELIMITER`, `"\n§\n"`), written atomically (temp file + replace, UTF-8 without BOM, LF). One fact per entry: the memory tool's drift guard refuses later writes when a file holds a single blob larger than the store limit, which is what an undelimited memory file looks like to it.

## Renaming an agent (title or handle)

A rename touches the definitions, the persona asset, the generated blocks, the Hermes profile and every profile that names the agent. Do it in this order; never rename the profile directory by hand.

1. **Edit the repos first.** In `agents/*-definitions.md` (general repo, or the personal repo for a personal agent): the `#### <Title> Agent` heading, `**Name:**`, `**Handle:**` and every prose hand-off that names the agent (`grep -rni '<oldname>' agents/` catches mentions inside other agents' descriptions). In the persona asset of that repo: the object key is the handle — rename it and any mention in `summary`/`extras`. In [`scripts/sync_agents.py`](scripts/sync_agents.py): the handle is hardcoded in the `DEV_LOOP_TEAM` block and in the standards map. Refresh the docs that list the agent (`skills/agentic-workflow/SKILL.md`, `skills/agentic-workflow/references/ai-workflow-loops.md`, the roster row in [Hermes harness configuration](../../harness/hermes.md) — realign the table padding when the new name changes the length).
2. **Refresh the installed copies of the changed files only** (`personas.json`, `sync_agents.py`, the agentic-workflow skill and reference). Never blanket-copy the directory: the installed `SKILL.md` can legitimately differ from the repo copy.
3. **Rename the Hermes profile with the CLI**: `env -u HERMES_HOME hermes profile rename <old-handle> <new-handle>` (clear `HERMES_HOME` when running from inside a profile session). It stops the old gateway, moves `profiles/<old>` → `profiles/<new>`, recreates the wrapper alias, migrates the session/routing identity for Bot Mode group chats and hot-serves the renamed profile; the Agents-view look keys (`shape`, `created`) survive the move.
4. **Scope and run the forward sync** for the renamed handle and every profile whose `SOUL.md` or persona extras named the old handle: `grep -li '@<old-handle>' $HERMES_HOME/profiles/*/SOUL.md` lists them, `--check` prints the plan, then `python3 skills/agent-roster-sync/scripts/sync_agents.py --hermes-home <root> --only <new-handle> --only <teammate> …`. The sync rewrites `SOUL.md` (and `profile.yaml` when the title or summary changed) for those handles only, leaves unrelated pre-existing drift untouched, and re-keys the handle in the state file's `agents` map.
5. **Verify**: read the top of the renamed `SOUL.md` with `read_file` (identity line names the new handle) and `profile.yaml` (`title`, `sectionId`); `grep -rni '<old-handle>' $HERMES_HOME/profiles/*/SOUL.md $HERMES_HOME/profiles/*/profile.yaml $HERMES_HOME/state/agent-roster-sync.json` returns nothing; the scoped `--check` exits `0`; one read-only one-shot `hermes -p <new-handle> chat -q …` answers with the new identity.
6. **Record**: a `**Rename**` bullet in the log of the repo that owns the agent (`log.md`) naming the old and new name, and update any article or page that lists the roster by name.

## Maintaining this skill in the repo

This skill lives in two identical copies: the canonical one in the `agentic-workflow` repo at `skills/agent-roster-sync/` (with a `SKILL.md` that follows repo standards) and the installed Hermes copy at `$HERMES_HOME/skills/autonomous-ai-agents/agent-roster-sync/`. A personal companion repo holds only its own definitions and `agents/personal-agents-personas.json`.

1. Edit the repo copy first (`skills/agent-roster-sync/SKILL.md`, `scripts/sync_agents.py`, `assets/personas.json`).
2. Keep it valid for the repo: `SKILL.md` frontmatter uses only Agent Skills fields (`name`, `description`, `license`, `allowed-tools`, `metadata`, `compatibility` — put author/version under `metadata`, never a top-level `type`); every directory needs an `index.md` without frontmatter listing its files; use relative markdown links only.
3. Validate: `skills-ref validate ./skills/agent-roster-sync` (the PyPI 0.1.x package exposes the same validator as `agentskills validate ./skills/agent-roster-sync`; install it into a scratch venv if absent).
4. Bookkeeping in the repo: update the file map in [`docs/reference.md`](../../docs/reference.md) when files are added or renamed, `skills/index.md` if the skill summary changed, `overview.md` when the coverage map changes, and prepend a bullet to today's section in `log.md`.
5. Refresh the installed copy (the whole directory, including `assets/blocks.json` and `references/`): `rm -rf "$HERMES_HOME/skills/autonomous-ai-agents/agent-roster-sync" && cp -r skills/agent-roster-sync "$HERMES_HOME/skills/autonomous-ai-agents/agent-roster-sync"`, then run `python3 <installed>/scripts/sync_agents.py --check` with `--hermes-home <root>` and the changed handles (`--only <handle>`) to confirm it still resolves both repos and exits `0`; a full check keeps exiting `2` while unrelated pre-existing drift remains.
6. **Test behaviour on a throwaway copy of the repos plus a throwaway `--hermes-home` before touching the real roster: synthetic profiles with `SOUL.md` + `profile.yaml` exercise `--push`, round-trip `render_soul(parse(...))` against the original `SOUL.md`, and `--push --update-existing` drift. Fast pre-flight for script changes: import `scripts/sync_agents.py` as a module and, over synthetic profiles in a `tempfile.TemporaryDirectory()`, assert every `render_soul` → `extract_from_profile` field round-trips (`title`, `role`, `summary`, `extras`, `rules`, `dev_standards`, `dev_loop`, section) and `reverse_audit` reports `different=0` — it catches a generated block being read back as extras, or a missing flag check, before the real roster is touched. Run the two-repo paths with a throwaway personal repo (a directory holding `agents/personal-agents-definitions.md` + `agents/personal-agents-personas.json`) too.

## Pitfalls

- **Slow creation.** `hermes profile create` syncs bundled skills and plugins per profile and can take 1–2 minutes per agent. Run a multi-agent sync in the background and wait for exit; never kill it mid-create. A half-created profile (missing `SOUL.md` or roster metadata) is finished by rerunning the script.
- **Handles are identifiers.** Preserve handles exactly as written in the definitions (handles are opaque identifiers, even a misspelled one); do not silently "fix" one — flag it to the user and follow [Renaming an agent](#renaming-an-agent-title-or-handle) when a rename is wanted.
- **A rename is a cascade, not a one-line edit.** The old handle also sits in `DEV_LOOP_TEAM` in the sync script, in other agents' persona `extras` and hand-off lines, and in their regenerated `SOUL.md`. After the rename, grep the old name case-insensitively across both repos and `$HERMES_HOME` (excluding `logs/`, `cache/`, `sessions/`): only historical `log.md` bullets and generated wiki pages should still match — leave both (log history stays true; generated wikis regenerate their own pages) and tell the user the generated pages lag until they regenerate.
- **Other repos are out of scope for a rename.** Agent names also appear in the user's other projects (practice repos, their generated wikis). Do not sweep those silently — report the files that match and ask.
- **Never hand-edit `config.yaml`** for agents; use `hermes config set` (`hermes -p <handle> config set ...`).
- **Profile names** must be lowercase letters, digits, `-` or `_`; the script lowercases the handle.
- **Look keys** the user picked in the Agents view (`shape`, `color`, `hidden`, `pinned`, ...) must survive sync; the script preserves them.
- **Windows launcher.** `hermes` is a `.cmd` shim there, so the script invokes it through `cmd /c`.
- **Pass `--hermes-home` when running from a named profile.** `$HERMES_HOME` in a profile session is `.../profiles/<name>`, so a bare `sync_agents.py` run looks for `profiles/<handle>` under that profile folder and reports everything as missing; give the root Hermes home explicitly (`%LOCALAPPDATA%/hermes` on Windows, `~/.hermes` on POSIX).
- **Two repos, two roots.** `--repo` / `$AGENTIC_WORKFLOW_REPO` is the general definitions repo; `--personal-repo` / `$AGENTIC_WORKFLOW_PERSONAL_REPO` is the optional personal companion repo. Pointing the personal variable at the general repo (or the other way round) is harmless only when that directory holds the expected definitions file — otherwise the repo resolves as `none` and personal agents drop out of the roster audit.
- **Pick the direction that owns the change.** Forward sync overwrites `SOUL.md` from the definitions; reverse push overwrites definitions from the Hermes agent. If you edited `SOUL.md` in Hermes and want to keep it, `--push --update-existing`; if the repo definition is the intended source, run the forward sync instead.
- **A pushed definition is a proposal.** Review `git diff` before committing: when the Hermes agent had no `## Role` or description, the script writes the `profile.yaml` description or a `TODO:` placeholder as the Role.
- **A new profile does not see the shared skills library until it is mounted.** `hermes profile create` seeds a private copy of the bundled skills only; skills in a shared library outside the profile tree do not appear in `hermes -p <handle> skills list` (and cannot be attached with `cron create --skill`) until the profile sets `skills.create_dir` + `skills.external_dirs` to the shared root, runs `skills opt-out`, and has its seeded copy pruned (see forward sync step 4). Keep `profiles/<handle>/skills/` free of skill directories afterwards — a same-named local copy shadows the shared one.
- **Profiles outside the definitions surface as reverse drift.** A helper agent created only in Hermes (not intended for the repo definitions) makes `--check` list it under `Hermes agents not in the definitions yet`; either `--push` it into the matching definitions section or tell the user it is intentionally unregistered rather than silently ignoring the drift.
- **Scope sync and check with `--only` when unrelated drift exists.** A real roster usually carries pre-existing drift (an unrelated profile whose `profile.yaml` summary lags the persona asset, or Hermes-only helper profiles with no definition). A full forward sync rewrites that unrelated profile too, and a full `--check` keeps exiting `2` on the old drift; run both with repeated `--only <handle>` for the handles the change owns, confirm the scoped `--check` exits `0`, and report the untouched pre-existing drift to the user instead of silently absorbing it.
- **Diff the two copies before refreshing either — either side can be newer.** The repo copy and the installed copy drift independently: the installed `SKILL.md` can carry workflow notes the repo lacks while the repo `assets/personas.json` carries newer persona entries. Diff `SKILL.md`, `scripts/sync_agents.py` and `assets/personas.json`, merge the newer side into the repo copy first, then copy repo → installed. Normalize CRLF→LF on any file copied from a Windows-side copy (repo `.gitattributes` is `eol=lf`); note that Python's `Path.write_text` on Windows emits CRLF, so write repo files with `write_bytes` / `newline=""` and compare with `diff --strip-trailing-cr` before calling a copy stale. An edit made to the installed copy alone (for example a `skill_manage` patch) is not done until it is mirrored into the repo copy — otherwise the next refresh from the repo drops it.
- **End a definition block at any heading of equal or higher level.** `####` blocks stop at `####`/`###`/`##`/`#`; if the parser only stops at `#` headings, a trailing section such as `## Related` appended after the last agent is swallowed into that agent's Role and rendered into its `SOUL.md`. Fix the parser, then run the forward sync so the polluted `SOUL.md` is rewritten; a forward `--check` cannot catch it because it compares against the same parse.
- **`AGENTS.md` is a protected agent-instruction write.** Editing it (or a repo's bundle schema file) opens an approval prompt; if it times out the write is refused and must not be retried or routed around. Keep the file's claims true instead — leave the directories/skills it names in that repo (a pinned `llm-wiki` copy in the private companion is the usual price), link moved material by public repo URL, and report the pending schema edit to the user.
- **State lags HEAD after the doc edits.** The forward sync records the HEAD commit of each repo at run time, before the harness/log edits are committed; after committing them, re-run the scoped sync (`--only <handle>`), which reports `= unchanged` and advances the recorded commits to the new HEADs.
- **A cron-driven agent needs two extra profile settings beyond the persona.** `hermes -p <handle> config set cron.allow_agent_scheduling true` so its cron runs keep the `cronjob` toolset (loop prevention strips `cronjob`, `messaging`, `clarify` from cron runs otherwise), and jobs that report back to the user for an answer use `--deliver inbox` (the reply continues that run's session, so the agent can re-arm the watch from the reply turn). Verify live with one triggered run, not just `cron list`: check `cron/executions.db` (completed), the watch job's state in `jobs.json`, and the run session in the profile's `state.db`.
- **Adding a Dev Loop agent changes every Dev Loop teammate's `SOUL.md`.** Add the handle to `dev_loop_team` in [`assets/blocks.json`](assets/blocks.json) (and the walled-team list in `skills/agentic-workflow/references/ai-workflow-loops.md` plus the roster table in `skills/agentic-workflow/SKILL.md`), then run the scoped forward sync with `--only <new-handle>` AND `--only <each existing dev-loop handle>` — syncing only the new agent leaves every teammate's team block stale and `--check` keeps reporting them `~ would update (SOUL.md)`.
- **Machine-specific locations belong in the config file, not the repo.** `~/Dev/<you>/...` paths and clone URLs are exactly the personal layer the split removed: pin them in `agent-roster-sync.json` in the Hermes home (or `--config` / `$AGENTIC_WORKFLOW_CONFIG`), keep the script, skills and docs path-free, and never hardcode a companion repo URL in the general repo.
- **A state file from before the split points at one repo.** The old single-repo state (`{repo, last_commit}`) is read as the history of whichever repo its `repo` path matches; the other repo reports a first sync. Do not copy a `last_commit` between repos.

## Verification

- `hermes profile list` shows `default` plus one profile per definition handle.
- Each `profiles/<handle>/profile.yaml` has `description`, `ui_meta.hermes-bots.title` equal to the definition Name, and the expected `sectionId` / `sectionName`.
- Each `profiles/<handle>/SOUL.md` starts with `# <Title>` and its `## Role` matches the repo definition text.
- Each sync state entry (`repos.general.last_commit`, `repos.personal.last_commit`) equals that repo's `git rev-parse HEAD` after a successful run.
- `python3 skills/agent-roster-sync/scripts/sync_agents.py --check` exits `0` for the synced handles right after a sync (pass `--only <handle>` when unrelated pre-existing drift remains).
- After creating a profile, run one small real task through it one-shot (`env -u HERMES_HOME hermes -p <handle> chat -q "<a task it owns, phrased without paths>"` — `chat -q` is the verified one-shot form; clear `HERMES_HOME` when running from inside a profile session) and check the answer/artifact — it proves the generated `SOUL.md`, the profile memory and the shared skill all load in a fresh session. Phrase that first task read-only ("… report …, change no files, no log entry"): a working agent follows its own write and logging rules, and verification must not edit the user's data.
- After a reverse `--push`, `--push --check` reports `added=0 updated=0` and the forward `--check` shows the pushed agents as `= unchanged` (definition + persona render back to the same `SOUL.md`), with the new rows in [Hermes harness configuration](../../harness/hermes.md) and a `**Reverse sync**` bullet in the log of each repo that changed.

## Related

- [General agents definitions](../../agents/general-agents-definitions.md)
- [Hermes harness configuration](../../harness/hermes.md)
- [Repo split](references/repo-split.md)
- [agentic-workflow skill](../agentic-workflow/SKILL.md)
