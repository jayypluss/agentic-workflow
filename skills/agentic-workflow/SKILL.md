---
name: agentic-workflow
description: Stack-independent process layer for AI-assisted software development covering spec-driven development, BDD/TDD, modular architecture, multi-agent separation of duties, a seven-stage delivery loop, and context engineering. Use when defining or applying a project's AI development workflow, planning or delegating engineering tasks to agents, or reviewing agent output.
metadata:
  author: "jayypluss"
  version: "1.0.0"
---

# Agentic Workflow

A stack-independent process layer for AI-assisted software development: how requirements become specs, specs become tasks, tasks become validated changes, and which agent owns each step. Treat the AI as an engineering-team multiplier, not an autonomous code generator.

Full specification: [references/ai-workflow-loops.md](references/ai-workflow-loops.md).

## When to Use

- Designing or refining the AI development process for a repository.
- Turning requirements into specs, BDD scenarios, architecture decisions, and implementable tasks.
- Coordinating multiple agents (or separate agent profiles/sessions) on a feature.
- Reviewing agent output and deciding whether it is ready to integrate.
- Don't use for: a trivial edit that needs no spec, tests, or review; framework-specific coding conventions (keep those in the project's own docs).

## Core Principles

- Document every step of the way in the repo's document-based documentation hierarchy, and reflect it to issues with references.
- Match the documentation format to the step: SDD specs, BDD Given/When/Then scenarios, TDD tests, ADRs, architecture diagrams.
- Use graphs and visualizations (for example Mermaid) whenever possible.
- For planning steps, state the decisions to be made and the impact of each alternative.
- Do not let one agent define, implement, and approve the same feature without independent validation.
- Keep the Dev Loop walled: Dev Loop agents co-operate only with other Dev Loop agents. Engineering standards are owned inside the loop — Backend (server/platform), Frontend (client/web), DevOps (CI/CD, environments, delivery, monitoring) — so questions go to them rather than to Dev Guru, who stays a Specialist outside the loop.
- Keep agents as client-agnostic as possible (definitions live in `agents/`); assume Hermes Agent (profiles under `~/.hermes/profiles/`, wired into the client's Dev Loop section, harness config in `harness/hermes.md`) as the first client only.

## Quick Reference

### Techniques

| Technique | What it gives you |
| --- | --- |
| Spec-Driven Development (SDD) — high priority | Define requirements, constraints, expected behavior, and acceptance criteria before implementation. AI works from explicit specifications; tasks become independently implementable with less ambiguity. |
| Behavior-Driven Development (BDD) | Describe expected behavior with Given/When/Then scenarios. Connects business requirements to implementation, feeds AI-generated tests, and prevents regressions. |
| Modular Architecture / Domain-Driven Design | Break the application into bounded contexts and independent modules. Enables parallel AI implementation, reduces coupling, establishes clear ownership. |
| Multi-Agent Development | Assign specialized agents to architecture, implementation, testing, documentation, and code review. Parallelizes work, allows independent reviews, reduces context overload. |
| Test-Driven Development (TDD) | Generate tests before implementation and verify behavior afterward. Prevents superficial implementations, makes refactoring safer, provides objective completion criteria. |
| CI and Automated Quality Gates | Enforce linting, type checking, tests, security checks, and build validation so AI-generated code cannot silently introduce defects. |

### Seven-Stage Development Workflow

| # | Stage | What happens | Deliverables |
| --- | --- | --- | --- |
| 1 | Product Definition | Define the problem, target users, business objectives, and scope. | PRD, user personas, functional requirements |
| 2 | Specification | Translate requirements into actionable specifications. | User stories, acceptance criteria, BDD scenarios |
| 3 | Architecture Design | Establish boundaries, modules, APIs, data models, technical decisions. | Architecture diagrams, ADRs, API contracts |
| 4 | Task Decomposition | Break features into small, independently implementable tasks. | Implementation plans, dependencies, task definitions |
| 5 | AI-Assisted Implementation | Delegate tasks to specialized agents with explicit context and constraints. | Implementation, tests, documentation |
| 6 | Validation and Review | Run automated quality checks and independent code reviews. | Test reports, review findings, approved changes |
| 7 | Integration and Deployment | Merge validated changes, deploy, monitor, collect feedback. | Release notes, deployment artifacts, monitoring |

### Agent Roster

| Agent | Owns |
| --- | --- |
| Orchestrator Agent | Coordinates tasks and redirects subtasks to other agents; distributes, monitors, integrates. |
| Product Owner Agent | Requirements and user stories. |
| Architect Agent | Architecture and technical decisions. |
| Planner Agent | Task decomposition. |
| Backend Agent | APIs, database, business logic; server-side engineering standards (performance, security, code quality, backend architecture, testing). |
| Frontend Agent | UI, state management, integration; client-side and web standards (accessibility, performance, security, SEO, frontend architecture, testing). |
| DevOps Agent | CI/CD pipelines, automated quality gates, environments, deployment artifacts, monitoring and feedback. |
| QA Agent | Test scenarios and automated tests. |
| Reviewer Agent | Code quality, security, architecture compliance. |
| Manager Agent | Standing watch on a project/repo's ongoing work (30-minute cadence) — stuck or overlapping work, token spend, user blockers; closes when work is done. |
| Documentarian Agent | Technical documentation. |

## Procedure

1. **Locate the stage.** Identify which of the seven stages applies to the request and which agent owns it. Completion: stage and owner are named.
2. **Produce the stage deliverables.** Produce every deliverable listed for that stage in its defined format. Completion: each artifact exists and is linked from the issue with the proper reference.
3. **Plan explicitly.** For planning and design steps, list the decisions to be made and the impact of each alternative. Completion: decisions and alternatives are recorded with the artifact.
4. **Delegate with explicit context.** Hand agents only the relevant context layer plus constraints. Completion: every task has an owner, acceptance criteria, and a definition of done.
5. **Parallelize safely.** Parallelize only independent modules/tasks; sequence dependencies. Resolve conflicts at the coordinator or after leaf results return. Completion: no two concurrent tasks write the same bounded context.
6. **Validate independently.** Run automated gates (lint, type check, tests, security, build) and review from a separate session with little to no shared context. Completion: gates pass and an independent reviewer approves.
7. **Integrate and record.** Merge validated changes, update docs and issues, report outcomes. Completion: integration artifacts exist and the issue history references every artifact.

For agent setup, model-selection thresholds, and hierarchical orchestration rules, read [references/ai-workflow-loops.md](references/ai-workflow-loops.md).

## Context Engineering

Structure the project so an agent easily finds the context each task needs, without pulling unnecessary context:

- **Global context** — project-wide instructions.
- **Domain context** — module-specific architecture and business rules.
- **Task context** — implementation requirements.
- **Execution context** — current changes, test results, and blockers.

## Concurrent agent PRs: an integration branch instead of `main`

When several delegated tasks open PRs against `main`, stale and overlapping branches go
`CONFLICTING` and merges bounce. Point the whole stack at one integration branch (`dev`).
For short delivery bursts, merge into `dev` as each PR validates (steps below). For
long-running implementations (many tasks/waves over days) go one step further after step 4:
keep the PRs open on top of each other as a labelled stack (label `stack`, no self-merge) and
merge the whole stack at once when everything is done — see the two "Long-running
implementations" and "Worktree lifecycle" subsections below.

1. **Create `dev` from `main`**: `git fetch origin && git push origin origin/main:refs/heads/dev`,
   then `git fetch origin dev:dev`. Leave `main` untouched. (Bonus: a deploy workflow gated on
   pushes to `main` stays quiet while `dev` moves.)
2. **Retarget every open PR in a loop**: `gh pr edit <n> --repo <owner>/<repo> --base dev`, then
   verify with `gh pr list --state open --json number,baseRefName,mergeable,mergeStateStatus`.
   Mergeability reads `UNKNOWN` for a few seconds after a base change — re-poll or check locally.
3. **Check conflicts locally, don't trust the UI**: `git merge-tree --write-tree --name-only
   origin/main origin/<head>` (exit 1 = conflict; the paths before the `CONFLICT` lines are the
   conflicting files). Log/doc branches usually clash only in append-at-top log files;
   independent code branches stay clean.
4. **Rewrite the delivery protocol in the pending work items — the card body is the worker's
   prompt.** For every not-yet-started card: reset to `origin/dev`, `gh pr create --base dev`,
   rebase onto `origin/dev` when it moved, self-merge into `dev`, never push/merge to `main`,
   metadata records `base_branch: 'dev'`. Also patch any orchestrator/fan-out card's *common
   footer template* that gets copied into child cards, plus its carry-forward rules so future
   phases repeat the protocol. A card already `running` was dispatched with the old text — let
   it finish and retarget its PR when it opens.
5. **Record the process change in the repo's own docs/log** through one PR against `dev` — it
   doubles as the live check that merges into `dev` work.
6. **Order existing PRs before merging**: clean ones first (each rebased on the latest
   `origin/dev`), then small log-file conflicts (keep both entries). Treat stale docs-refresh PRs
   whose diffs overlap as close-and-replace — read their comments for "counts measured before X"
   staleness notes instead of resolving conflicts into outdated text.

Pitfalls:
- Retargeting a PR does not clear its conflicts: `dev` starts at `main`'s tip, so a stale branch
  stays `CONFLICTING` until rebased. The fast mode is every PR targets `dev` + rebase-on-move
  and self-merge per card (downstream branches from the latest `dev`); the long-running mode
  keeps PRs open in a `stack` and merges them all at once (see "Long-running implementations").
- `hermes kanban edit <id> --body "$(cat body.txt)"` replaces a whole card body — transform the
  stored text to a file first and pass it with `$(cat …)`; never quote a whole body inline.
- `hermes kanban ls` can hang while workers are writing to the board; read the board SQLite
  read-only instead (tables `tasks`, `task_links(parent_id, child_id)`, `task_events`,
  `task_comments`, `task_runs`). UI/chat card ids are short prefixes (`4e2864`) of `t_<hex>` ids —
  match with `id LIKE '%<prefix>%'`.
- Kanban CLI shape: `comment --author <name>` exists, `unblock` takes `--reason` only, `complete`
  works on a `blocked` card, and a CLI call from inside a spawned worker may need
  `env -u HERMES_DELEGATED_CHILD_CONTEXT -u HERMES_SUPERVISED_CHILD` to bypass the child guard.
- **`dev` moves under you while clearing the backlog.** Running workers keep merging into `dev`;
  `git fetch` and rebase each branch on the latest `origin/dev` immediately before pushing — never
  from a cached snapshot. A card dispatched before the protocol switch can open/merge a PR against
  `main`: once it lands, check `git merge-base --is-ancestor origin/main origin/dev` and, if `main`
  is not an ancestor, merge `origin/main` into `dev` (never rewrite shared history to hide the
  split) so `dev` stays a superset for promotion.
- **Unblock dependent cards as soon as their prerequisite PR merges into `dev`:** append the
  `dev` delivery note to the blocked card's body (that body becomes the next worker's prompt) and
  call `hermes kanban unblock <id> --reason 'PR #<n> merged into dev as <sha>'`.
- **After the merge train only live PRs stay open.** Close stale docs-refresh PRs (overlapping
  diffs, counts invalidated by later merges) instead of resolving conflicts into outdated numbers.
- **Promotion is a separate step.** Report `git rev-list --count origin/main..origin/dev` and
  whether `origin/main` is an ancestor of `origin/dev`; never describe `dev` merges as being on
  `main`. Git mechanics for the merge train (force-with-lease per branch, log/mirror conflict
  rules) are in the `github` skill, `references/pr-workflow.md` §10.

### Long-running implementations: open a PR stack (no self-merge)

When work will run for many tasks/waves (days) and the user wants one merge at the end:

1. **Label:** create `stack` once (`gh label create stack`). A PR is "in the stack" iff it
   carries that label. Keep unrelated docs PRs unlabelled so they don't become stack bases.
2. **Card delivery protocol (paste into every pending card body and orchestrator footer
   template):** base the branch on the open `stack` PR of a kanban parent task — never on
   `main`, never on an arbitrary newest PR:
   - run `gh pr list --repo <owner>/<repo> --state open --label stack --limit 100 --json number,title,headRefName,baseRefName`;
   - if an open `stack` PR belongs to one of the card's parent tasks (T-nn in PR title or head
     branch), `base = headRefName` of the highest-numbered such PR; otherwise `base = dev`;
   - `git fetch origin <base> && git reset --hard origin/<base>` (use `origin/dev` when base is
     `dev`), never `main`; commit; run Verify;
   - `git push -u origin <branch>` then `gh pr create --repo <owner>/<repo> --base <base> --label stack --head <branch> ...`;
   - **do NOT self-merge** — leave the PR open as a link in the stack; block if creation is
     denied; record `metadata={pr, base_branch, ...}`.
   Why parent-based: arbitrary "newest PR" stacking breaks parallel siblings (a child would base
   on an unrelated sibling and miss its own dependency's code); parent-based stacking always
   carries the dependency it needs while producing a chain wherever the task graph is a chain.
3. **Running cards keep the prompt they were dispatched with** — edit only `todo`/`ready`
   cards and orchestrator footers; retarget or label a PR manually if an already-running card
   opens it against `dev`.
4. **Merge the whole stack at once at the end:** merge bottom-up. Native order:
   `gh pr list --state open --label stack --json number,baseRefName,headRefName`; repeatedly pick
   the PR whose `baseRefName` is `dev` (or a branch already merged) and
   `gh pr merge <n> --repo <owner>/<repo> --merge`; GitHub retargets its children to `dev`, so
   repeat until no `stack` PR remains. Equivalently merge locally in topological order into
   `dev` (`git merge --no-ff <pr-branch>`) and push `dev`. Promote `dev` → `main` as its own
   PR/merge (pushes to `main` may trigger deploy workflows).
5. **Never rewrite shared history to hide a split:** a card dispatched before the switch may
   self-merge into `dev` or even `main`; if `main` advanced, check
   `git merge-base --is-ancestor origin/main origin/dev` and merge `origin/main` into `dev` if not.

### Worktree lifecycle: delete a worktree as soon as its work is merged to `dev`

Worktrees pile up (one per card) and hide stale state. Make cleanup part of the merge routine:

1. **After each PR merges into `dev`** (and periodically), enumerate worktrees with
   `git worktree list --porcelain` and decide "merged" for each non-main worktree:
   - `git merge-base --is-ancestor <HEAD> origin/dev` → merged (not rebased), **or**
   - the PR for that head branch is `MERGED`
     (`gh pr list --state all --head <branch> --json number,state,baseRefName`); a rebased
     branch's local HEAD is not an ancestor after force-push (its remote branch may also be
     auto-deleted) — look the branch up by name, not by SHA.
2. **Only clean up after a card is `done` and its PR is merged — never while workers may be
   using the worktree.** Exempt paths of non-done cards (kanban read-only SQLite
   `workspace_path`), **and also exempt any worktree whose checked-out branch matches an active
   card's branch** — a running worker can create or rename its own worktree (e.g. a `*-verify`
   path) that the card's `workspace_path` does not name; a running task's HEAD also often
   equals a `dev` commit *before* its first commit and would look merged. Keep ad-hoc
   worktrees whose PR is open or closed-unmerged.
3. **Remove:** `git worktree remove --force <path>` (force because untracked `node_modules`/
   `.venv` live there), then `git worktree prune`. If removal fails with `Permission denied` /
   locked, a worker may be active — stop, do not retry destructively; the registration can
   disappear while the directory survives as an unregistered stale copy (delete it later by
   exact path when nobody is running). On Windows, long paths make git fail with
   `Filename too long` / `error: failed to delete`; delete the leftover directory with
   PowerShell `Remove-Item -LiteralPath "\\?\C:\...\.worktrees\<dir>" -Recurse -Force` (needs
   interactive approval when the turn is unattended) and run `git worktree prune` again.
   Worktrees created for intermediate rebases/merge trains are removed in the same session
   once pushed/merged.

## Pitfalls

- **Skipping the spec:** starting implementation before requirements and acceptance criteria exist produces ambiguous, unreviewable work.
- **One agent defines, implements, and approves:** removes independent validation; separate the roles.
- **Whole-feature context in one session:** causes context overload; split by bounded context or specialized agent profile.
- **Parallelizing dependent tasks:** agents collide on shared files; parallelize only independent modules.
- **Client-specific assumptions in shared specs:** keep workflow rules client-agnostic; isolate client setup (profiles, Dev Loop wiring).
- **Unrecorded planning decisions:** unstated alternatives resurface during implementation; record the decision and its impacts.

## Verification

- The stage's deliverables exist, in the required format, and are linked from the issue.
- Every implementation task had acceptance criteria or BDD scenarios before code was written.
- Automated quality gates pass.
- An independent reviewer validated the change in a separate, low-context session.
- Planning decisions and alternatives are recorded.
