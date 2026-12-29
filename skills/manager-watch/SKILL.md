---
name: manager-watch
description: Use when the Manager runs a scheduled project/repo check or when an agent starts, re-arms or closes a Manager watch; gathers live work state (kanban, cron, sessions, worktrees), reports stuck, overlapping or token-wasting work, and manages the one-watch-per-repo cron job.
metadata:
  author: "jayypluss"
  version: "1.0.0"
---

# Manager Watch

One watch per project/repo: a **single recurring Manager cron job** in the `manager` Hermes profile (`every 30m`, continuity on, workdir set to the repo, delivery `inbox`, this skill attached). Each fire injects the job's own previous report as context, so the same Manager thread continues check after check instead of starting over.

Controller + snapshot script: [`scripts/manager_watch.py`](scripts/manager_watch.py). It is read-only for `gather`, and drives the watch job through the `hermes` CLI for `start`, `next`, `block`, `close`, `status`.

## When to Use

- **Start:** an agent (usually `@orchestrator`) or the user starts a big task — long-running, spawning subtasks. Start one watch for its project/repo half an hour ahead.
- **Check (the watch fires):** gather the snapshot, verify what looks suspicious, report to the user through the Inbox.
- **Answer (the user replied in the Inbox thread after a blocked report):** re-check only if needed; if work is unblocked/running again, resume the watch 30 minutes later; if still blocked, report and stay paused; if done, close.
- Don't use for: one-off questions, finished projects with no active work, or watching another repo than this watch's project.

## Commands

Use the Hermes Python (`python` on Windows, `python3` on POSIX) and absolute repo paths.

| Purpose | Command |
| --- | --- |
| Start a watch (idempotent, reuses an existing watch for the repo) | `python <skill>/scripts/manager_watch.py start --repo "<abs repo path>" [--project "<name>"] [--interval 30m]` |
| Gather the live snapshot (read-only) | `python <skill>/scripts/manager_watch.py gather --repo "<abs repo path>" [--window 45]` |
| Resume the watch ~30 minutes from now | `python <skill>/scripts/manager_watch.py next --repo "<abs repo path>"` |
| Pause the watch — blocked on the user | `python <skill>/scripts/manager_watch.py block --repo "<abs repo path>"` |
| Pause the watch — work done for now | `python <skill>/scripts/manager_watch.py close --repo "<abs repo path>"` |
| Show watch jobs | `python <skill>/scripts/manager_watch.py status [--repo "<abs repo path>"]` |

The watch job is named `manager-<repo-slug>`; `--job <name|id>` works in place of `--repo` on `next`/`block`/`close`/`status`. All commands locate the Hermes home themselves (pass `--root` only when override is needed).

## Starting a watch (step 1)

When a big task starts, the agent scheduling it runs `start` once for that project/repo:

```bash
python "<skill>/scripts/manager_watch.py" start --repo "C:/path/to/repo" --project "<project name>"
```

- It creates the single `manager-<slug>` cron job in the `manager` profile, scheduled `every 30m` so the **first check is 30 minutes ahead**, with continuity, workdir, inbox delivery and this skill attached.
- One watch per project/repo: if the repo already has an active watch, `start` reports it and creates nothing; if it has a paused watch, `start` resumes it (same job, same chat). Never create a second watch job for the same repo.
- Do not run `start` yourself from inside your own watch check — the watch already exists.

## The check (steps 2–3)

1. **Gather first.** Run `gather --repo "<repo>" --window 45`. It reads the live system across every Hermes profile, scoped to the watched repo: kanban cards are attributed to the repo through their `workspace_path` and `task_links` component (unattributed cards are reported only as a count), cron jobs by workdir, sessions by cwd/git repo, worktrees for the repo and the repos of running/blocked cards; an all-projects token line stays for context. It prints auto-flagged signals at the top and a full snapshot below.
2. **Verify before flagging.** Everything is read-only data. Confirm a suspicious item against the live system before reporting it — read the card (`hermes kanban show <id>` or the read-only `kanban.db`), the cron job (`hermes -p <profile> cron list --all` or its profile `cron/jobs.json`), the run history (`hermes -p <profile> cron runs <job>`), or a session's last messages. A heartbeat inside the last ~10 minutes is normal progress; label anything you could not verify as unverified instead of guessing. Never invent ids, states or numbers.
3. **Judge the four concerns.**
   - **Stuck:** running card whose `last_heartbeat_at` is older than ~10 minutes or whose runtime passed `max_runtime_seconds`; kanban-sourced session with no activity for >10 minutes; cron job overdue past its `next_run_at` (enabled, not paused); cron execution running >20 minutes without progress; repeated failures (`status` error/service failure on the card or job).
   - **Overlap / conflict risk:** two running cards sharing the same `workspace_path` or the same branch; active cron jobs sharing a workdir; two open sessions in the same workspace; duplicate work on the same item (two cards/jobs/sessions for the same task, repeated checks or agents spending tokens on the same thing). Multiple running cards in one repo on **separate** worktrees are normal parallel work — only flag real collisions (same workspace/branch/files) or redundant identical scopes.
   - **Token spend:** report the window total and the top repos/sessions from `gather`; flag sessions with very high spend/call counts (the script marks `>= 300k` tokens or `>= 80` calls) and anything that looks like repeated wasted runs (failing cron jobs, agents looping on a blocked card, duplicate sessions doing the same work). Use the numbers the script measured; don't estimate.
   - **Blocked on the user:** anything only the user can answer or authorize (decisions, credentials, approvals, missing context), including cards in `blocked` state and reports the previous check already asked about.
4. **Schedule next (step 3 / 4.1 / 4.2).**
   - **Work is ongoing and nothing blocks the user:** do **nothing** to the job — the recurring watch already fires again 30 minutes later with this report as its continuity. State the next check time in the report.
   - **Blocked on the user:** put exactly what is needed first in the report, then run `block --repo "<repo>"` so the watch pauses and does not burn tokens while waiting. Do **not** schedule a next check. Tell the user to answer in this thread: when they answer, the Inbox continues this same session and you resume the watch 30 minutes after the answer.
   - **Everything for this project/repo is done for the time being:** report the summary and what is left for the user to do or check (pending review, ready/todo cards, branches/PRs to look at), then run `close --repo "<repo>"` — no further check is scheduled.
5. **Report.** Your final response IS what gets delivered to the user's Inbox (cron runs are autonomous: you cannot ask a synchronous question — put asks in the report and pause the watch). Keep it short and structured:

```markdown
**Manager check — <project> (<time>)**

**Blocked on you:** <exact ask and why, or "Nothing blocked on you.">

**Stuck:** <card/job/session id + what stalled + evidence, or "None.">

**Overlap / conflict risk:** <shared workspace/branch/job/session or redundant work, or "None seen.">

**Token spend:** <window total + top repo/session; flag waste> 

**What changed since last check:** <short> (omit on the first check)

**Next:** <next check ~HH:MM> | <paused until you answer> | <watch closed — what is left for you>
```

## After the user answers a blocked report (step 4.1)

The Inbox continuation runs you in the same session, under the Manager profile, with the report and the user's answer in context.

1. If the answer removes the block and the work is running again, resume the watch for 30 minutes from now:
   ```bash
   python "<skill>/scripts/manager_watch.py" next --repo "<repo>"
   ```
   Confirm in one sentence what is now unblocked and when the next check is. Do not run the full check again unless the answer requires verifying the new state (then `gather` first).
2. If the answer does not unblock the work (a different answer is still needed), say exactly what is still missing and leave the watch paused — run `block --repo "<repo>"` (a no-op if already paused).
3. If the answer confirms the project work is done for now, summarize what is left for the user and run `close --repo "<repo>"`.

## Handing work off to Dev Loop agents (kanban cards)

When the user asks the Manager to delegate work (not watch it), hand it to the Dev Loop agent that owns it as a **kanban card** on the shared board — never to an agent outside the Dev Loop:

- `hermes kanban create "<title>" --body-file <file> --assignee <handle> --workspace "dir:<abs path>" --created-by manager --idempotency-key <slug> --json` — the card body is the worker's prompt, so make it self-contained: verified state (paths, remote URLs, SHAs, ids), exact steps, constraints (what NOT to touch), and what to report. Write the body to a scratch file first.
- `--workspace "dir:<path>"` runs the worker in a real checkout (use the parent folder when the card renames the folder itself). `--parent <card-id>` chains cards so overlapping edits run one after another — don't let two cards edit the same repo at once; chain rather than parallelize when scopes overlap.
- The gateway dispatcher (`kanban.dispatch_in_gateway: true`, ~60s interval) promotes `todo` cards whose parents are done and spawns `hermes -p <assignee>` workers — no manual `hermes kanban dispatch` is needed. Verify with read-only `kanban.db`: `tasks` (`status`, `worker_pid`, `last_heartbeat_at`, `current_run_id`) and `task_links(parent_id, child_id)`.
- Picking the owner: repo/git/CI/branch/cron-automation work → `devops`; README, docs and cross-repo reference sweeps → `documentarian` (the `repo-readme` skill covers READMEs). Times the user answers a clarify late: write the assumption into the card body and ask the worker to record the decision in a card comment.
- GitHub facts for a private repo are checkable without `gh`: the stored git credential helper token works — `git credential fill` (never print the password) + `api.github.com/repos/<owner>/<name>` / `.../pulls?state=open` / `.../branches` via urllib, or `GIT_TERMINAL_PROMPT=0 git ls-remote <url> HEAD` (a renamed repo redirects; the API returns the current `full_name`).

## Pitfalls

- **The final response is the report.** Nothing else reaches the user from a cron check; a tool-call summary without a clear final report delivers nothing useful.
- **Cron checks cannot ask follow-up questions.** Anything needing the user goes into the report, and the watch pauses (`block`) until they reply in that thread.
- **Paused ≠ closed for re-arming.** A paused watch keeps its job id, continuity chain and history; `start` or `next` resumes the same job, so don't delete or recreate the job to "schedule again".
- **A check must not try to re-arm a one-shot from inside its own run.** The watch is a recurring `every 30m` job on purpose: a one-shot's `resume --at` called during its own run is overwritten when the run ends (`repeat.completed` already bumped, `_advance_after_run` completes it). The recurring job simply stays scheduled; `block`/`close` pause it and the pause survives the run's end.
- **The Manager profile needs `cron.allow_agent_scheduling: true`** so cron runs keep the `cronjob` toolset (loop prevention strips it otherwise). The script still drives the job through `hermes -p manager cron …` with the ambient profile env cleared.
- **`hermes cron run <job>` blocks until the check finishes** (a full check takes ~2–3 min). Trigger it in the background or with a long timeout, or start the watch for ~1 min ahead and wait; verify from the manager profile's `cron/executions.db` (`status='completed'`, `finished_at`), the job record in `cron/jobs.json` (`state`, `last_run_at`), and the run session in `profiles/manager/state.db` (`sessions.source='cron'`, its `messages`; the Inbox item carries the `cron_inbox` marker). Killing the CLI mid-run does not cancel the run.
- **One watch per repo.** `start` is idempotent; check `status` before manually creating anything.
- **Read-only investigation.** `gather` only reads (`mode=ro` SQLite); do not edit other profiles' sessions, memory or cron jobs. The only write a check makes is pausing/resuming its own watch job (and, after the user answers, `next`).
- **Windows host.** `hermes` is a `.cmd` shim and `gh` is not on the Windows PATH; don't call `wsl`. Use Windows/PowerShell-compatible paths and the `hermes` CLI. The script handles `cmd /c` itself.
- **Time windows.** Spend numbers come from session rows active in the `--window` (default 45 min, matching the 30-minute cadence with slack); they are not a billing report. Say the window in the report.
- **Don't flag normal parallel work.** Separate worktrees/branches for independent cards are expected. Flag shared workspace paths, shared branches, duplicate scopes or agents working the same card.

## Verification

- `status --repo "<repo>"` shows one watch job, `schedule=every 30m`, continuity on, workdir = repo, deliver `inbox`.
- A check run leaves the job enabled when ongoing, `state=paused`/`enabled=False` when blocked or closed.
- After `next`, the job is enabled with `next_run_at` about 30 minutes ahead.
- Every finding in the report cites a card/job/session id and what the live data showed.
