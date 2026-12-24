---
type: Reference
title: AI workflow loops
description: Full workflow specification covering techniques, the seven-stage workflow, agent setup, model selection, orchestration, and context engineering.
categories: [References]
tags: [agentic-workflow, workflow, reference]
status: stable
generated: { by: "human:jayypluss", at: "2026-12-18T21:58:00Z" }
---

# AI workflow loops

- Engineering team multiplier, rather than an autonomous code generator
- Established development process where AI understands the architecture, implement isolated features, validate its work, and collaborate with other agents with minimal conflicts and without compromising maintainability
- Every step of the way should be documented in this repo's official document-based documentation hierarchy, and reflected to issues when applied, with the proper references
	- Each step should have their own documentation patterns and syntaxes (SDD, BDD, TDD, etc.)
- Use graphs/chart and visualizations whenever possible (like Mermaid Charts)
- For planning steps, be clear about the decisions that have to be made and the impacts of each alternative


## Techniques

1. Spec-Driven Development (SDD)

Define requirements, constraints, expected behavior, and acceptance criteria before implementation.
High priority
- AI works from explicit specifications.
- Reduces ambiguous implementations.
- Makes tasks independently implementable.


2. Behavior-Driven Development (BDD)

Describe expected behavior through Given/When/Then scenarios.
- AI-generated tests.
- Connects business requirements to implementation.
- Helps prevent regressions.


3. Modular Architecture / Domain-Driven Design

Break the application into bounded contexts and independent modules.
- Allows parallel AI implementation.
- Reduces coupling.
- Establishes clear ownership of responsibilities.


4. Multi-Agent Development

Assign specialized agents to architecture, implementation, testing, documentation, and code review.
- Parallelizes development.
- Allows independent reviews.
- Reduces context overload.


5. Test-Driven Development (TDD)

Use AI to generate tests before implementation and verify behavior afterward.
- Prevents superficial implementations.
- Makes refactoring safer.
- Provides objective completion criteria.


6. Continuous Integration and Automated Quality Gates

Enforce linting, type checking, tests, security checks, and build validation.
- Prevents AI-generated code from silently introducing defects.
- Ensures consistent quality across agents.


## Recommended development workflow


1. Product Definition
- Define the problem, target users, business objectives, and scope.
- Deliverables: PRD, user personas, functional requirements.

2. Specification
- Translate requirements into actionable specifications.
- Deliverables: user stories, acceptance criteria, BDD scenarios.

3. Architecture Design
- Establish application boundaries, modules, APIs, data models, and technical decisions.
- Deliverables: architecture diagrams, ADRs, API contracts.

4. Task Decomposition
- Break features into small, independently implementable tasks.
- Deliverables: implementation plans, dependencies, task definitions.

5. AI-Assisted Implementation
- Delegate tasks to specialized agents with explicit context and constraints.
- Deliverables: implementation, tests, documentation.

6. Validation and Review
- Run automated quality checks and independent code reviews.
- Deliverables: test reports, review findings, approved changes.

7. Integration and Deployment
- Merge validated changes, deploy, monitor, and collect feedback.
- Deliverables: release notes, deployment artifacts, monitoring.


## Agents

- Separate tasks between different agents
- AI should not be responsible for defining, implementing, and approving the same feature without independent validation.
- The Dev Loop is walled: Dev Loop agents co-operate only with other Dev Loop agents (`@project-kickoffer`, `@projects-runner`, `@orchestrator`, `@product-owner`, `@planner`, `@architect`, `@backend`, `@frontend`, `@devops`, `@documentarian`, `@reviewer`, `@qa`, `@manager`). Engineering standards are owned inside the loop — `@backend` for server/platform, `@frontend` for client/web, `@devops` for delivery — so standards questions go to them instead of `@dev-guru`, who stays a Specialist outside the Dev Loop.
- Keep agents as agnostic to AI clients as possible, but assume Hermes Agent (client) is being used at first. Client-agnostic agent definitions live in [`agents/general-agents-definitions.md`](../../../agents/general-agents-definitions.md) (personal agents can be added from a companion private repo that the agent-roster-sync skill merges via `--personal-repo`). Different Agents for each step of the flow will be set up in the client (placed under the "Dev Loop" section in the client's "Agents" page). Agents/profiles configs for Hermes are placed under `~/.hermes/profiles/` (https://hermesagent.com/docs/user-guide/profiles); Hermes harness configuration is recorded in [`harness/hermes.md`](../../../harness/hermes.md).
	- If no different agents/profiles are created/available yet, ask the user if wants to create them or set them up.
- Suggest the best models to use for each agent/purpose.
	- Initial preference (for first iterations), hold it for standard/fallback:
		- DeepSeek Flash 4.1 (via OpenCode Go)
		- DeepSeek Flash 4.1 (via DeepSeek Platform)
	- From this, suggest initial (and to be agreed on) default for each task/agent. 
	- The threshold should be:
		- Model will excel in the given task 
		- Use cheap models (similar token price to DeepSeek Flash 4.1 is a good base) or slightly more expensive
		- Use free models for very simple tasks if it won't affect the output too much (list each and why should be used)
		- Don't hallucinate (verify when in doubt)
		- Prefer doing a task well instead of fast (especially if token prices are way higher)
		- If very beneficial to use a more expensive model, analyze and ask for approval presenting the appliable comparisons
		- Whenever a change of agent is in order (identified as plausible given the above specs), appoint so
- Use hierarchical orchestration
	- A coordinator agent distributes tasks, monitors progress, and integrates results.
	- Parallelize what's possible and sequentialize what's needed
	- Keep an eye to identify and avoid conflicts. When detected on the go, re-direct sub-sessions down the tree or resolve them after getting back the leafs results, as per judgment given the context (like to avoid unecessary token leak)
	- Validations should be done sequentially from a separate session with little to no context


### Agents definitions

#### Orchestrator Agent

Coordinate tasks and redirect subtasks to other agents.


#### Product Owner Agent

Requirements and user stories


#### Architect Agent

Architecture and technical decisions


#### Planner Agent

Task decomposition


#### Backend Agent

APIs, database, business logic; server-side standards

(owns the server-side engineering standards the Dev Loop works to)

#### Frontend Agent

UI, state management, integration; client-side standards

(owns the client-side and web engineering standards the Dev Loop works to)

#### DevOps Agent

CI/CD pipelines, quality gates, environments, deployment artifacts, monitoring and feedback

(owns the delivery-side engineering standards the Dev Loop works to)

#### QA Agent

Test scenarios and automated tests


#### Reviewer Agent

Code quality, security, architecture compliance


#### Documentarian Agent

Technical documentation


#### Manager Agent

Keeps a standing 30-minute watch on a project/repo's ongoing work: flags stuck or overlapping work and needless token spend, reports what is blocked on the user, and closes the watch when the work is done.


## Context Engineering

Structure the project in such way that the AI will easily find where to look for the context it needs for each task, avoiding uncessary context.

- Global context: project-wide instructions.
- Domain context: module-specific architecture and business rules.
- Task context: implementation requirements.
- Execution context: current changes, test results, and blockers.

## Related

- [Agentic workflow skill](../SKILL.md)
- [General agents definitions](../../../agents/general-agents-definitions.md)
- [Hermes harness configuration](../../../harness/hermes.md)
