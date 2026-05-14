# BereketAI v2 — Portfolio Rebuild

## What this project is

A modern full-stack rebuild of **BereketAI**, a Turkish SME e-commerce assistant
the user previously built in Streamlit + Groq. This rebuild trades the
single-file Streamlit prototype for a polished, demo-quality, deployable web
application suitable for **portfolio / interview** use.

The original BereketAI lives at `C:\Users\ceren\BereketAI\` and is **read-only
reference** — we mine it for entities, AI prompts, module semantics, and seed
data. We never modify it.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.x (async), PostgreSQL, Pydantic v2, Groq SDK, `slowapi` rate limiting, `structlog`.
- **Frontend:** Next.js 14+ App Router, TypeScript (strict), Tailwind CSS, shadcn/ui, TanStack Query, recharts, sonner.
- **AI:** Groq `llama-3.3-70b-versatile` (carries over the original BereketAI v1 choice — fast inference + free tier suits the portfolio demo target).
- **Infra (dev):** Docker Compose (postgres + backend + frontend).
- **Infra (deploy):** Railway (backend + postgres), Vercel (frontend).

## Scope (demo-first)

Three modules are built deeply; five are stubbed as "Yakında":

| Build deep | Stubbed |
|------------|---------|
| Ana Panel (dashboard) | Sipariş Yönetimi |
| Strateji Odası (streaming chat) | Ürün Yönetimi |
| Rakip Radarı (competitor) | Müşteri Yorum Analizi |
|  | Stok Asistanı |
|  | Finans Merkezi |

**Explicit non-goals for v1:**
- No Alembic — `Base.metadata.create_all()` + seed script.
- No multi-tenancy, no real auth (one hardcoded demo user).
- No real scraping — competitor data is seeded.
- No Celery — FastAPI `BackgroundTasks` where async is needed.
- No mobile app, no i18n (Turkish only).

## Repository layout

```
projem/
├── ClaudeAgents/                     # agent team (source of truth)
├── .claude/agents/                   # Claude Code subagent wrappers
├── backend/
│   ├── app/
│   │   ├── main.py                   # FastAPI app factory
│   │   ├── config.py                 # pydantic-settings
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   ├── init.py               # create_all on startup
│   │   │   └── models/               # SQLAlchemy models
│   │   ├── api/v1/                   # versioned routers
│   │   ├── schemas/                  # Pydantic models
│   │   ├── services/                 # business logic
│   │   ├── ai/
│   │   │   ├── client.py             # shared Anthropic client
│   │   │   └── prompts/              # ported from BereketAI llm_service.py
│   │   └── observability/
│   ├── seeds/
│   │   ├── seed_data/                # CSVs from BereketAI/exports/
│   │   └── seeder.py
│   ├── tests/
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx            # root
│   │   │   ├── page.tsx              # landing
│   │   │   └── uygulama/             # the app (Turkish: "application")
│   │   │       ├── layout.tsx        # sidebar + demo banner
│   │   │       ├── page.tsx          # Ana Panel
│   │   │       ├── strateji/         # Strateji Odası
│   │   │       ├── rakip-radari/     # Rakip Radarı
│   │   │       └── (stubs)/          # Yakında pages
│   │   ├── components/
│   │   │   ├── ui/                   # shadcn primitives
│   │   │   ├── features/
│   │   │   └── layout/
│   │   ├── lib/
│   │   │   ├── api/                  # typed API client
│   │   │   └── utils.ts
│   │   ├── hooks/
│   │   └── styles/
│   ├── public/
│   └── package.json
├── docs/
│   ├── specs/                        # system-architect output
│   └── adr/                          # architecture decisions
├── docker-compose.yml
├── .env.example
├── Claude.md                         # this file
└── README.md                         # for the GitHub repo (Phase 5)
```

## Build & run (dev)

```powershell
# from c:\Users\ceren\projem
copy .env.example .env                    # fill in GROQ_API_KEY
docker compose up --build                 # postgres + backend + frontend
# backend  -> http://localhost:8000
# frontend -> http://localhost:3000
# healthz  -> http://localhost:8000/healthz
```

Standalone (without Docker):

```powershell
# backend
cd backend
uv venv && uv pip install -e .            # or: python -m venv .venv && pip install -e .
uvicorn app.main:app --reload --port 8000

# frontend (in another shell)
cd frontend
pnpm install
pnpm dev
```

## Agent team

This project is built by a team of specialized agents defined under
[ClaudeAgents/](./ClaudeAgents/) and registered as Claude Code subagents under
[.claude/agents/](./.claude/agents/).

| Agent | Owns |
|-------|------|
| [system-architect](./ClaudeAgents/system-architect/) | Module specs under `docs/specs/`, ADRs |
| [backend-developer](./ClaudeAgents/backend-developer/) | FastAPI service, DB models, AI prompt ports |
| [ui-ux-developer](./ClaudeAgents/ui-ux-developer/) | Next.js pages, components, design system |
| [code-reviewer](./ClaudeAgents/code-reviewer/) | Independent code review before merge |

**Workflow:** `system-architect` writes a spec → `backend-developer` and
`ui-ux-developer` implement in parallel → `code-reviewer` reviews → user
approves → merge.

## Reference: original BereketAI (read-only)

- `C:\Users\ceren\BereketAI\app.py` — module routing, sidebar order.
- `C:\Users\ceren\BereketAI\llm_service.py` — 14 AI prompts. We port these three: `ana_panel_ozeti_ai` (L124), `strateji_sohbet_motoru` (L369), `rakip_fiyat_stratejisi_ai` (L399).
- `C:\Users\ceren\BereketAI\modules\ana_panel.py` — KPI calc + Bereket Skoru formula.
- `C:\Users\ceren\BereketAI\modules\strateji_odasi.py` — chat state + context assembly.
- `C:\Users\ceren\BereketAI\modules\rakip_radari.py` — competitor matching logic.
- `C:\Users\ceren\BereketAI\exports\*.csv` — seed data (copy to `backend/seeds/seed_data/`).

Plan file: `C:\Users\ceren\.claude\plans\prancy-kindling-hartmanis.md`.
