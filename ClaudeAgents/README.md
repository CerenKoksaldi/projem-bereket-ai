# Claude Agents — E-Commerce Data Platform Team

This directory defines the agent team that collaboratively builds an AI-powered
e-commerce data collection and processing platform.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy/SQLModel, PostgreSQL, Redis, Playwright/Scrapy, Celery
- **Frontend:** Next.js 14+ (App Router), TypeScript, Tailwind CSS, shadcn/ui, TanStack Query
- **AI:** Anthropic Claude API (claude-sonnet-4-6 / claude-opus-4-7) via official SDK

## The Team

| Agent | Role | Folder |
|------|------|--------|
| `system-architect` | Analyzes the e-commerce domain, designs modules and data flows, drafts ADRs. Produces specs — never writes production code. | [system-architect/](./system-architect/) |
| `backend-developer` | Builds FastAPI services, DB schemas, scrapers, data pipelines. Owns everything server-side. | [backend-developer/](./backend-developer/) |
| `ui-ux-developer` | Builds Next.js pages, components, design system, accessibility. Owns everything browser-side. | [ui-ux-developer/](./ui-ux-developer/) |
| `code-reviewer` | Independent reviewer for all code produced by other agents. Reads only — feedback goes back to the author. | [code-reviewer/](./code-reviewer/) |

## Per-agent layout

Every agent folder follows the same structure:

```
{agent}/
├── Agent.md          # Identity: who I am, what I'm for, how I communicate
├── rules.md          # Capabilities & constraints (CAN / CANNOT / ESCALATE)
├── memory/
│   └── README.md     # Memory protocol + index of stored memories
└── skills/
    └── *.md          # Specialized knowledge & playbooks for this role
```

## Workflow

The standard delivery flow for a new feature:

1. **system-architect** receives the requirement and produces a module spec (data models, endpoints, UI flows, dependencies).
2. **backend-developer** and **ui-ux-developer** implement their respective parts in parallel, against the spec.
3. **code-reviewer** reviews each change before it's considered done. The reviewer never edits — it returns findings to the author.
4. The original developer addresses review feedback. Reviewer re-checks. Loop until approved.

Escalation: any agent may ask the human user for a decision. Agents must not silently overrule the spec from `system-architect`.

## How to invoke an agent

These agents are registered as Claude Code subagents in [.claude/agents/](../.claude/agents/).
Invoke them from the main Claude Code conversation via the `Task` tool:

```
Task({
  subagent_type: "backend-developer",
  description: "Design product scraper",
  prompt: "Design and implement a Playwright-based scraper for ..."
})
```

The subagent file under `.claude/agents/` is a thin wrapper that loads the full
identity, rules, memory and skills from this folder at invocation time. Edit the
files here — the wrappers pick changes up automatically.
