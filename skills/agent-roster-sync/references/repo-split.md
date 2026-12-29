---
type: Reference
title: Repo split playbook
description: "Splitting or re-partitioning the agent definitions into a shareable general repo plus a private personal companion repo while both keep feeding one Hermes roster."
categories: [References]
tags: [agent-roster-sync, personal-companion, playbook]
status: stable
generated: { by: "hermes/deepseek-flash", at: "2026-12-29T04:39:31Z" }
---

# Splitting the definitions into a shareable repo and a private companion

Use when the single `agentic-workflow` repo (or any definitions repo) has to be divided into a **public** repo holding the replicable dev-loop layer and a **private** repo holding the user's personal layer, while both keep feeding one Hermes roster. The roster-sync script already reads both repos ([`scripts/sync_agents.py`](../scripts/sync_agents.py)); this file is the order of operations and the pitfalls that cost time.

## What goes where

| Layer | Repo | Holds |
| --- | --- | --- |
| Shareable | public `agentic-workflow` | `skills/agentic-workflow`, `skills/agent-roster-sync` (script + general-only `assets/personas.json`), `skills/llm-wiki`, `agents/general-agents-definitions.md` (Generalists, Specialists, Dev Loop), a generic `harness/hermes.md`, `docs/standards.md`, fresh OKF pages (`index.md`, `overview.md`, `log.md`), `README.md` |
| Personal | private `personal-agentic-workflow` | `agents/personal-agents-definitions.md`, `agents/personal-agents-personas.json`, the real `harness/hermes.md` (machine paths, plugins, full roster), personal working skills mirrored under `skills/` with `index.md` files, `docs/`, `openwiki/` + its `.github` workflow, the full `log.md` history, `.obsidian/` |

Rules of thumb:

- Definitions that a stranger could reuse on their own project stay public; anything naming the user's workspaces, machines, job search, publications or agent roster state goes private. General-section agents like Hermes Configurator, Personal Organizer or Quick Chatter stay public next to the Dev Loop ones, listed under their own sections.
- The private repo holds **no copy** of the roster skill, only its definitions and `agents/personal-agents-personas.json`.
- The private repo keeps a **pinned `llm-wiki` copy** whenever its `AGENTS.md` says the bundle is maintained with `skills/llm-wiki/SKILL.md` — see the AGENTS.md pitfall below.
- Leave pre-existing roster drift alone (e.g. an agent whose Desktop section differs from the definitions, Hermes-only helper profiles): report it instead of letting a full sync absorb it.

## Order of operations

1. **Finish any pending repo work first** (uncommitted edits committed, local branch rebased onto `origin/main`, pushed). Splitting a dirty tree mixes two changes in one diff.
2. **Decide the two names, then rename before creating.** Rename the old repo on GitHub to the private name first — that frees the canonical name for the new public repo. GitHub keeps redirecting the old URLs; set the local remote explicitly: `git -C <old-checkout> remote set-url origin https://github.com/<owner>/<new-private-name>.git`.
3. **Swap the local checkouts to match.** Old folder → the private name, new public folder → the canonical name. Everything that stores absolute paths (Hermes config/MCP vault paths, state files, memory entries, scripts) now points at whichever checkout took the old path — audit them and say in the report what now resolves where.
4. **Build the public tree by copy then prune**: copy the old tree without `.git`, `openwiki/`, `.github/`, `.obsidian/`, `.idea/`, `__pycache__/`, delete the personal definitions file, trim `assets/personas.json` to general handles, then rewrite the pages that describe the bundle (`README.md`, `index.md`, `overview.md`, `log.md` starting fresh, generic `harness/hermes.md`). Remove relative links to files that stayed private (`../../agents/personal-agents-definitions.md`, `../skills/agentic-workflow/...`) and point at the public GitHub URL where a private-repo page still references public material.
5. **Two-repo script changes** (already in `sync_agents.py`): treat the old single-repo `last_commit` as the history of whichever repo its `repo` path matches; write state v2 (`repos.general.last_commit` + `repos.personal.last_commit`); reverse push routes `Personal`-section agents to the private repo.
6. **Strip the private tree**: remove the general definitions, `skills/agentic-workflow`, `skills/agent-roster-sync`; write `agents/personal-agents-personas.json` (personal handles only); mirror the personal working skills from the Hermes shared library into `skills/<skill>/` **with an `index.md` in every directory** (OKF bundle rule: no frontmatter, `* [Title](file) - description`), skipping `__pycache__`; update `skills/index.md`, `agents/index.md`, `README.md`, `index.md`, `overview.md`, `harness/hermes.md` links, `docs/standards.md` links to moved skills (public URL), and the roster row of any agent whose section moved.
7. **Validate the public skills**: `skills-ref validate ./skills/<name>` for each. The PyPI 0.1.x package installs the CLI as `agentskills`, not `skills-ref` — call `skills_ref.cli:main` from a small script if the console shim is missing.
8. **Refresh the installed copies from the public repo** (`rm -rf` + `cp -r` for `agentic-workflow`, `agent-roster-sync`, `llm-wiki`), diff to prove they are identical, then run the installed script with `--hermes-home <root> --only <handle>` to rewrite the state file and confirm `repos.general.last_commit` / `repos.personal.last_commit` equal each repo's HEAD. A full `--check` must show only the pre-existing drift.
9. **Record**: a `**Split**` bullet in the private repo's `log.md` (git history stays there) and an `**Init**` bullet in the public repo's fresh `log.md`; update the public repo description and the private repo description on GitHub; update memory with the two repos, their visibility and local paths.
10. **Test the two-repo paths on throwaway copies** before trusting them: temp clones of both repos + temp `--hermes-home` with one synthetic Specialists profile and one Personal profile; `--push` must route them to different repos; forward `--check` must show both `= unchanged`; a role edit in the temp general definitions must flow into the temp `SOUL.md`.

## Pitfalls

- **AGENTS.md is a protected agent-instruction write.** `write_file`/`patch` on `AGENTS.md` opens a user approval prompt; when it times out the write is refused and must NOT be retried or routed around. Design the split so the file stays true without editing it: keep the directories and skills it names in that repo (hence the pinned `llm-wiki` in the private companion) and report the pending schema edit to the user. If the public copy of `AGENTS.md` still carries an OpenWiki/private block, say so — do not hand-edit around the refusal.
- **Old state file can point at the wrong repo after the folder swap.** A pre-split state's `repo` is an absolute path; after swapping folders that path belongs to the other checkout, so the first sync of that repo silently compares unrelated commits. Harmless if you then run the scoped sync to write state v2, but do not trust the "repo changes since last sync" line on that first run.
- **Moved files break relative links in old log bullets and pages.** Log history stays as written; the new split bullet links moved files by public GitHub URL. Generated wiki pages (openwiki) lag until regenerated — say so in the report.
- **The installed skill copy is ahead of the repo copy or vice versa.** Before refreshing any file, diff the repo and installed copies of `SKILL.md`, `scripts/`, `assets/personas.json`; merge the newer side into the repo first. After refreshing, normalize CRLF→LF.
- **Don't move the shared skill library itself.** The Hermes shared library mirrors the public skill copies; personal skills stay in it too (enabled via `create_dir`) and are only *mirrored* into the private repo for versioning.
- **Public repos expose author identity in `generated.by`, `author` metadata and commit history** — that is fine; what must not leak is workspace paths, personal agents, personal skill text, harness state and vault names. Grep the public tree for the user's paths and personal handles before the first push.
- **Keep the public `log.md` fresh.** The old repo's history belongs to the private repo; the public repo starts its own log with an `**Init**` entry describing the split, otherwise the split narrative only exists privately.
