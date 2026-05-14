# Phase 1 — Verification

Walking skeleton + presentable shell. After running through this checklist,
Phase 1 exit criteria are met and we can start Phase 2 (data model & seeding).

## Prerequisites

- Docker Desktop running, OR:
- Python 3.12+ and Node.js ≥ 20 + pnpm 9
- A Groq API key (https://console.groq.com/keys)

## 1. Configure environment

```powershell
# from c:\Users\ceren\projem
Copy-Item .env.example .env
# Open .env and replace `gsk_REPLACE_ME` with a real key.
```

## 2A. Run with Docker Compose (recommended)

```powershell
docker compose up --build
```

You should see, in order:
- `postgres` becoming healthy
- `backend` starting Uvicorn on `:8000`
- `frontend` starting Next.js dev server on `:3000`

## 2B. Run without Docker (alternative)

```powershell
# Terminal 1 — Postgres
docker run --rm -p 5432:5432 `
  -e POSTGRES_USER=bereket -e POSTGRES_PASSWORD=bereket -e POSTGRES_DB=bereket `
  postgres:16-alpine

# Terminal 2 — Backend
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
$env:DATABASE_URL = "postgresql+asyncpg://bereket:bereket@localhost:5432/bereket"
$env:GROQ_API_KEY = "<your key>"
uvicorn app.main:app --reload --port 8000

# Terminal 3 — Frontend
cd frontend
pnpm install
$env:NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000"
pnpm dev
```

## 3. Exit-criteria checks

### a) Backend health

```powershell
curl http://localhost:8000/healthz
```

Expected: HTTP 200, JSON like
```json
{"status":"ok","db":"ok","groq":"ok"}
```

If `groq` is `"skipped"`, `GROQ_API_KEY` was not set — fine for now.
If `groq` is `"error"`, the key is wrong or there's a network issue.
If `db` is `"error"`, Postgres isn't reachable.

### b) Landing page

Visit http://localhost:3000

Expected:
- Hero with "Türk KOBİ'leri için Sanal E-Ticaret CEO'su"
- "Demo'yu aç" button → routes to `/uygulama`
- Three feature cards (Ana Panel, Strateji Odası, Rakip Radarı)

### c) App shell

Visit http://localhost:3000/uygulama

Expected:
- Left sidebar with all 8 menu items
- Three active (Ana Panel, Strateji Odası, Rakip Radarı), five with "Yakında" badge
- Demo banner across the top: "Demo modu — veriler tohumlanmıştır, saatlik sıfırlanır."
- "Bağlantı kontrolü" card showing live health from the backend (Genel / Veritabanı / Claude)

### d) CORS

The `HealthStatus` component on `/uygulama` is a cross-origin fetch from
`localhost:3000` to `localhost:8000`. If the card shows green, CORS is working.
If it shows "Backend'e ulaşılamıyor" but `curl` works, check
`CORS_ORIGINS` in `.env` includes `http://localhost:3000`.

### e) OG card unfurl

Once `frontend/public/og.png` exists (see `frontend/public/README.md` for how to
generate it from `og.svg`):

1. Run `pnpm build && pnpm start` in `frontend/` to get production HTML
2. Paste `http://localhost:3000` into https://www.opengraph.xyz/
3. Confirm the title, description, and OG image render

(For deploy, repeat against the public URL.)

## 4. What's NOT in Phase 1 (yet)

- Database tables and seed data — Phase 2.
- Real KPI cards on Ana Panel — Phase 4.
- Streaming chat — Phase 3.
- Competitor radar — Phase 5.
- Deployed public URL — Phase 5.

If all checks above pass, Phase 1 is done. Proceed by asking
`system-architect` to write `docs/specs/0001-data-model.md`.
