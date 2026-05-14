# BereketAI v2

**AI destekli Türk KOBİ'leri için sanal e-ticaret CEO'su**

![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-14-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Groq](https://img.shields.io/badge/Groq-llama--3.3--70b-F55036?logo=groq&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/TailwindCSS-3-06B6D4?logo=tailwindcss&logoColor=white)

BereketAI v2 is a full-stack AI assistant that gives Turkish small and medium e-commerce businesses a single dashboard to track KPIs, chat with an AI strategist, and benchmark competitor pricing. It is a portfolio rebuild of BereketAI v1 (Streamlit prototype), replacing the single-file app with a production-grade FastAPI + Next.js architecture, persistent storage, and streaming AI responses.

---

## Architecture

```mermaid
graph LR
    Browser --> Frontend["Next.js 14\n(Vercel)"]
    Frontend -->|REST + SSE| Backend["FastAPI\n(Railway)"]
    Backend --> DB[("PostgreSQL\n(Railway)")]
    Backend -->|Groq SDK| LLM["Groq\nllama-3.3-70b"]
```

---

## Modules

| Module | Status | Description |
|--------|--------|-------------|
| Ana Panel | Live | KPI dashboard — ciro, sipariş sayısı, ortalama sepet, iade oranı; 30-gün ciro grafiği; Bereket Skoru (0–100); streaming AI özet |
| Strateji Odası | Live | Sanal CEO sohbet (SSE streaming) + görsel analiz paneli (recharts grafikleri) yan yana |
| Rakip Radarı | Live | Ürün seçici, fiyat karşılaştırma bar grafiği, AI rekabet stratejisi |
| Sipariş Yönetimi | Yakında | — |
| Ürün Yönetimi | Yakında | — |
| Müşteri Yorum Analizi | Yakında | — |
| Stok Asistanı | Yakında | — |
| Finans Merkezi | Yakında | — |

**Bereket Skoru** is a composite business-health index: Finansal %35 + Operasyon %30 + Müşteri %20 + Büyüme %15.

---

## Run Locally

**Backend**

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
# copy .env.example to .env and add GROQ_API_KEY
uvicorn app.main:app --reload --port 8000
```

**Frontend** (separate terminal)

```powershell
cd frontend
npm install
npm run dev
# open http://localhost:3000
```

API docs available at `http://localhost:8000/docs`.

---

## Tests

```powershell
cd backend
python -m pytest tests/ -v
```

78 tests covering API endpoints, service logic, Bereket Skoru calculation, and AI prompt assembly. Tests run against SQLite (`sqlite+aiosqlite:///./test.db`) with a mock Groq key — no external services required.

---

## Deploy

### Backend — Railway

1. Create a new Railway project, add a **PostgreSQL** service.
2. Add a second service from this repo with **root directory** `backend`. Railway detects `backend/Dockerfile` and builds the container.
3. Set environment variables on the backend service:
   - `DATABASE_URL` — paste the Postgres internal URL from Railway
   - `GROQ_API_KEY` — your Groq API key
   - `CORS_ORIGINS` — `https://<your-app>.vercel.app` (comma-separated if multiple)
   - `GROQ_DAILY_TOKEN_BUDGET` — e.g. `200000` (caps daily AI cost on public demo)
4. The Dockerfile binds to `$PORT` automatically; Railway sets it.
5. Smoke test: `curl https://<your-railway-url>/healthz` should return `{"status":"ok","db":"ok","groq":"ok"}`.

### Frontend — Vercel

1. Import this repo into Vercel, set **root directory** to `frontend`.
2. Set environment variable: `NEXT_PUBLIC_API_BASE_URL` = your Railway backend URL (no trailing slash).
3. Vercel auto-detects Next.js — no extra config needed.
4. After first deploy, copy the Vercel URL back into Railway's `CORS_ORIGINS` and redeploy the backend.

### Architecture decision

See [ADR-0001](docs/adr/0001-groq-uzerinden-llm-saglayicisi.md) for why Groq was chosen over Anthropic Claude.

---

## v1 vs v2

| | BereketAI v1 | BereketAI v2 |
|-|---|---|
| Frontend | Streamlit (Python) | Next.js 14, TypeScript, shadcn/ui |
| Backend | Single `app.py` | FastAPI, async SQLAlchemy, versioned API |
| Persistence | None (session state only) | SQLite (dev) / PostgreSQL (prod) |
| AI responses | Blocking, synchronous | Server-Sent Events (SSE streaming) |
| Competitor data | Hard-coded in module | Seeded DB, 45 records |
| Tests | None | 78 pytest tests |
| Deploy | `streamlit run` | Railway + Vercel |

---

## License

MIT
