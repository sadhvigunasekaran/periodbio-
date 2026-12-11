# PeriodBio — Menstrual Cycle Intelligence & Nutritional Wellness Platform

PeriodBio is a full-stack, science-informed menstrual health, cycle tracking, and personalised nutritional wellness platform. It combines an editorial dark-navy and plum React interface with a FastAPI REST backend, PostgreSQL + Row Level Security via Supabase, and contextual **BioPulse AI** guidance powered by Groq (`openai/gpt-oss-120b`).

---

## Key Features

- **User Accounts & Session Security:** Registration, sign-in/sign-out, Supabase Auth (JWT/JWKS verification) with automatic 401 token refresh + clean expired-session sign-out UX, and an optional isolated local SQLite/JWT mode for offline development and automated testing.
- **Adaptive Menstrual Cycle Tracking:** Period start/end date logging, editing, and deletion; variable cycle-length modelling (`21–45` days) with an approximate `14`-day luteal-phase anchor; forward-projected next-period estimation; cycle regularity & uncertainty window reporting; and monthly calendar visualisation.
- **Daily Symptom & Mood Analytics:** Multi-symptom check-ins, 1–10 mood and energy sliders, freeform notes, phase-correlated symptom frequency analytics, and full CRUD history.
- **Physiological & Metabolic Context:** Illustrative hormonal reference curves (oestrogen, progesterone, LH), phase-specific physiological explanations, optional Mifflin-St Jeor BMR estimation (with standard `1,700 kcal` educational reference fallback), micronutrient priorities, insulin sensitivity guidance, and hepatic oestrogen clearance context.
- **Indian-Diet-Aware Phase Nutrition:** Phase-specific food recommendations tailored to dietary preferences (`indian_balanced`, `vegetarian`, `eggetarian`, `vegan`, `pescatarian`, `general`), glycemic balance examples, and macro/micronutrient references.
- **BioPulse AI Assistant:** Backend-only Groq (`openai/gpt-oss-120b`) integration with cycle & recent symptom context, persistent multi-turn conversations, reasoning-token truncation recovery, Markdown rendering, and graceful offline fallbacks.
- **Personalised Profile Preferences:** Metric (`cm/kg`) and Imperial (`in/lb`) live biometric conversion, toggleable detailed educational/methodology notes (while always preserving core medical safety disclaimers), and transparent roadmap labelling for upcoming features.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript 5.7, Vite 6, Tailwind CSS v4, Recharts 2.15, React Router 7, Lucide Icons, `@supabase/supabase-js` |
| **Backend** | Python 3.11+ (tested on Python 3.14), FastAPI, Uvicorn, Pydantic v2, `httpx` (pooled `AsyncClient` via lifespan), PyJWT (`ES256`/`RS256` JWKS + `HS256`) |
| **Database & Auth** | Supabase PostgreSQL, Supabase Auth, Row Level Security (RLS) across all 6 tables; optional local SQLite repository for isolated testing |
| **AI Service** | Groq Chat Completions API (`openai/gpt-oss-120b`), backend-only |
| **Testing** | `pytest`, `pytest-asyncio`, `httpx.ASGITransport`, `tsc --noEmit`, `vite build` |

---

## Repository Structure

```text
periodbio/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, lifespan HTTP pools & middleware stack
│   │   ├── config.py            # Pydantic settings loaded from environment / .env
│   │   ├── auth.py              # Thread-safe Supabase JWKS & HS256 JWT verification
│   │   ├── http_clients.py      # Managed shared httpx.AsyncClient pools (Supabase & Groq)
│   │   ├── middleware.py        # Sliding-window API rate limiter & HTTP security headers
│   │   ├── db/repository.py     # SupabasePostgRESTRepository (RLS) & SQLiteRepository
│   │   ├── domain/              # Pure scientific cycle engine & physiology reference data
│   │   ├── models/schemas.py    # Strict Pydantic request/response validation schemas
│   │   ├── routers/             # health, auth_local, profile, cycles, symptoms, insights, biopulse
│   │   └── services/biopulse.py # Backend-only Groq AI client & prompt builder
│   ├── tests/                   # 127 isolated automated tests (never touch live/dev DBs)
│   ├── requirements.txt
│   ├── pytest.ini
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Routing & authenticated workspace shell
│   │   ├── context/AuthContext.tsx
│   │   ├── components/          # AppLayout, BrandMark, CycleVisuals, FormattedText, LogPeriodModal
│   │   ├── lib/                 # api.ts (401 refresh retry), supabase.ts, date.ts, types.ts
│   │   ├── pages/               # Auth, Dashboard, Calendar, Symptoms, Nutrition, BioPulse, Learn, Profile
│   │   └── styles/tokens.css    # Dark-navy / plum / rose design system tokens
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   └── .env.example
├── supabase/
│   ├── migrations/001_initial_schema.sql  # Additive schema, triggers, grants & 22 RLS policies
│   ├── schema.sql                         # Canonical schema mirror
│   └── scripts/
│       ├── migrate_sqlite.py              # Non-destructive read-only SQLite -> SQL migrator
│       └── verify_supabase_e2e.py         # Standalone live 2-user Auth Admin + RLS verifier
├── .gitignore
└── README.md
```

---

## Local Setup & Installation

### Prerequisites
- **Python 3.11+** (verified on Python 3.14)
- **Node.js 20+** and `npm`
- Optional for live cloud persistence: a **Supabase** project
- Optional for live BioPulse AI replies: a **Groq API key** (the rest of the platform works normally without it)

### 1. Backend Setup

```powershell
cd periodbio\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env`:
- For **local offline mode** (zero external accounts required): keep `DB_BACKEND=sqlite`.
- For **Supabase mode**: set `DB_BACKEND=supabase`, `SUPABASE_URL`, and `SUPABASE_PUBLISHABLE_KEY`.
- For **BioPulse AI**: set `GROQ_API_KEY` (kept strictly on the backend).

Start the backend (`http://127.0.0.1:8000`):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health check: `http://127.0.0.1:8000/health`
- Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`

### 2. Frontend Setup

```powershell
cd periodbio\frontend
npm install
Copy-Item .env.example .env
```

Edit `frontend/.env`:
- Keep `VITE_API_BASE_URL=http://127.0.0.1:8000`.
- For **Supabase mode**, fill in `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` (public/publishable values only — never place `GROQ_API_KEY` or `SUPABASE_SERVICE_ROLE_KEY` in frontend env).
- For **local SQLite mode**, leave the `VITE_SUPABASE_*` variables blank.

Start the frontend (`http://localhost:5173`):

```powershell
npm run dev
```

---

## Supabase Database Setup

1. Create a Supabase project and open the SQL Editor (or use the Supabase CLI).
2. Apply [`supabase/migrations/001_initial_schema.sql`](supabase/migrations/001_initial_schema.sql).
   - Creates 6 tables (`profiles`, `user_preferences`, `period_logs`, `symptom_logs`, `ai_conversations`, `ai_messages`), foreign-key indexes, `updated_at` triggers, a private `on_auth_user_created` auto-provisioning trigger, and **22 Row Level Security policies**.
   - Revokes all table access from `anon` and restricts `profiles` / `user_preferences` from direct client `DELETE` (account deletion cascades cleanly from `auth.users`).
3. In **Authentication → URL Configuration**, add your frontend origin (e.g. `http://localhost:5173`) to **Site URL** and **Redirect URLs**.
4. *(Optional)* To verify live two-user RLS isolation against a dedicated non-production Supabase project using temporary `@example.invalid` accounts (0 emails sent, automatic `ON DELETE CASCADE` cleanup):

```powershell
cd periodbio\backend
$env:SUPABASE_DEV_PROJECT_REF = "<your-dev-project-ref>"
$sec = Read-Host "Legacy service_role JWT (hidden)" -AsSecureString
$env:SUPABASE_SERVICE_ROLE_KEY = [System.Net.NetworkCredential]::new("", $sec).Password
Remove-Variable sec
.\.venv\Scripts\python.exe ..\supabase\scripts\verify_supabase_e2e.py
Remove-Item Env:SUPABASE_SERVICE_ROLE_KEY, Env:SUPABASE_DEV_PROJECT_REF
```

---

## REST API Summary

| Prefix | Purpose | Auth |
|---|---|---|
| `GET /health` | Service status, active DB backend, BioPulse readiness (never leaks secrets) | Public |
| `/api/v1/auth/*` | Local dev registration/login/session restore (`DB_BACKEND=sqlite` only) | Public / Bearer |
| `/api/v1/profile`, `/api/v1/profile/preferences` | User profile, optional BMR inputs, dietary & UI preferences | Bearer JWT |
| `/api/v1/cycles/status`, `/periods`, `/calendar` | Adaptive cycle status, period CRUD, monthly calendar projections | Bearer JWT |
| `/api/v1/symptoms`, `/symptoms/analytics` | Daily symptom check-ins, upsert/delete, phase-grouped analytics | Bearer JWT |
| `/api/v1/insights/today`, `/nutrition`, `/learn` | Daily cycle + physiology insights, phase nutrition, educational library | Bearer / Public |
| `/api/v1/biopulse/daily-insight`, `/symptom-advice`, `/chat`, `/conversations` | Context-aware Groq BioPulse AI & persistent conversation history | Bearer JWT |

---

## Automated Testing & Verification

All automated tests run against isolated temporary SQLite databases and mocked HTTP transports — they never modify development databases or live Supabase data.

### Backend Test Suite (127 Tests)

```powershell
cd periodbio\backend
.\.venv\Scripts\python.exe -m pytest -v
```

Covers:
- Legacy 28-day cycle parity & variable 21–45 day adaptive phase windows, forward projections, and regularity/uncertainty rules
- Authentication, JWT validation, and strict cross-user data isolation
- Full E2E CRUD workflows across profiles, periods, symptoms, insights, and BioPulse conversations
- BioPulse error handling, reasoning-model truncation recovery, and Supabase schema/RLS static checks
- Application hardening: lifespan `HTTPClientPool` cleanup, concurrent header isolation, BioPulse/auth/IP-ceiling rate limiting, HTTP security headers & conditional HSTS, `PeriodLogUpdate` validation, and PostgREST error mapping

### Frontend Type Check & Production Build

```powershell
cd periodbio\frontend
npm run build
```

---

## Security & Privacy Highlights

- **Zero exposed secrets:** `.env`, `secrets.toml`, and `*.db` files are excluded via `.gitignore`. `GROQ_API_KEY` is strictly backend-only, and `SUPABASE_SERVICE_ROLE_KEY` is never used by the running app or frontend.
- **Database-enforced isolation:** Every Supabase table enforces PostgreSQL Row Level Security scoped to `auth.uid()`, with per-request user JWT forwarding (no shared auth headers on pooled HTTP clients).
- **API Hardening:** Sliding-window rate limiting (`15 req/min` on BioPulse `POST`, `20 req/min` per IP on auth `POST`, `120 req/min` general), plus standard security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cross-Origin-Opener-Policy`, `Content-Security-Policy`, `Cache-Control: no-store` on `/api/*`, and HSTS on HTTPS/production).

---

## Scientific & Medical Disclaimer

PeriodBio provides menstrual cycle tracking, calendar-based phase estimates, and illustrative general wellness and nutrition information. Predicted dates, phase boundaries, hormonal curves, BMR estimates, and micronutrient/insulin/hepatic indicators are **educational estimates** — not medical diagnosis, laboratory measurements, fertility monitoring, or contraception advice. Always consult a qualified healthcare professional for severe, sudden, new, or persistent symptoms.
