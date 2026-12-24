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
