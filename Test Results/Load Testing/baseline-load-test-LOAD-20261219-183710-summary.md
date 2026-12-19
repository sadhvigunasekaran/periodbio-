# PeriodBio — Baseline Load Test Summary (100 Virtual Users, 60 Seconds)

## Execution Overview

| Field | Value |
|---|---|
| **Run ID** | `LOAD-20261219-183710` |
| **Environment** | `ISOLATED_LOCAL_SQLITE (MOCK_AI)` |
| **Tool** | Python 3.12 asyncio + httpx.AsyncClient 0.29.0 (zero extra installs; /tmp/periodbio_backend_venv) |
| **Target Backend** | `http://127.0.0.1:8001` (disposable SQLite) |
| **Target Frontend** | `http://127.0.0.1:5174` (local auth) |
| **Local Mock AI** | `http://127.0.0.1:8002` (`local_mock_groq`) |
| **Rate Limiting** | ENABLED (exact production defaults: 120/min general, 15/min biopulse, 20/min auth, 4x NAT IP ceiling) |
| **X-Forwarded-For Spoofing** | Disabled (`127.0.0.1` actual client identity) |
| **Virtual Users** | `100` configured / `100` peak concurrent |
| **Duration** | `60.0s` configured / `60.004s` actual |
| **Pacing (Think Time)** | `0.80s–1.20s` uniform jitter per VU |
| **Total Iterations** | `5,987` |
| **Started / Ended (UTC)** | `2026-12-19T18:37:12.251931+00:00` → `2026-12-19T18:38:12.255664+00:00` |

## Throughput & Reliability

| Metric | Value |
|---|---:|
| Total Requests Completed | **5,987** |
| Actual Throughput (RPS) | **99.78 req/s** |
| Successful Responses (`2xx`) | 940 (15.67 req/s) |
| Failed / Non-`2xx` Responses (Total) | 5,047 (84.30%) |
| — Rate-Limited (`HTTP 429`) | 5,047 (84.30%) |
| — Other `4xx` | 0 |
| — Server Errors (`5xx`) | 0 |
| — Timeouts | 0 |
| — Connection / Network Failures | 0 |
| Non-Rate-Limit Error Rate | **0.00%** |

### HTTP Status Code Distribution

| Status / Outcome | Count | Share |
|---|---:|---:|
| `200` | 940 | 15.70% |
| `429` | 5,047 | 84.30% |

## Response Time Percentiles (ms)

| Cohort | Min | Avg | Median (p50) | p90 | p95 | p99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| **All Requests (5,987)** | 2.38 | 4.41 | 2.97 | 6.59 | 11.63 | 26.47 | 69.12 |
| **Successful `2xx` Only (940)** | 2.93 | 10.20 | 6.87 | 21.64 | 26.95 | 52.45 | 66.45 |
| **Rate-Limited `429` Only (5,047)** | 2.38 | 3.33 | 2.87 | 4.16 | 5.15 | 8.40 | 69.12 |

## Endpoint-Wise Breakdown

| Endpoint | Wt% | Reqs | RPS | `2xx` | `429` | Other Err | Avg (ms) | p95 (ms) | Max (ms) | `2xx` p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `GET /api/v1/insights/today` | 25% | 1,571 | 26.18 | 138 | 1,433 | 0 | 4.26 | 10.77 | 66.38 | 30.21 |
| `GET /api/v1/cycles/calendar` | 15% | 912 | 15.20 | 81 | 831 | 0 | 4.22 | 11.16 | 54.54 | 26.60 |
| `GET /api/v1/symptoms` | 12% | 718 | 11.97 | 73 | 645 | 0 | 4.45 | 11.65 | 57.07 | 30.53 |
| `GET /api/v1/symptoms/analytics` | 10% | 601 | 10.02 | 53 | 548 | 0 | 4.38 | 11.41 | 66.45 | 39.63 |
| `GET /api/v1/insights/nutrition` | 10% | 577 | 9.62 | 65 | 512 | 0 | 4.59 | 14.30 | 67.33 | 26.64 |
| `GET /api/v1/profile` | 8% | 476 | 7.93 | 37 | 439 | 0 | 4.10 | 8.86 | 69.12 | 28.08 |
| `GET /api/v1/cycles/periods` | 5% | 295 | 4.92 | 33 | 262 | 0 | 4.53 | 15.76 | 46.84 | 30.00 |
| `GET /api/v1/insights/learn` | 5% | 263 | 4.38 | 120 | 143 | 0 | 3.56 | 6.11 | 14.65 | 7.80 |
| `POST /api/v1/biopulse/daily-insight` | 5% | 294 | 4.90 | 60 | 234 | 0 | 6.84 | 19.82 | 64.67 | 56.83 |
| `GET /health` | 5% | 280 | 4.67 | 280 | 0 | 0 | 4.07 | 6.52 | 17.73 | 6.52 |

## Process CPU & Memory Telemetry

| Process | Avg CPU % | Peak CPU % | Avg RSS (MB) | Peak RSS (MB) |
|---|---:|---:|---:|---:|
| Isolated FastAPI Backend (`:8001`) | 14.0% | 60.9% | 76.2 | 80.5 |
| Local Mock Groq Server (`:8002`) | 0.1% | 1.0% | 17.0 | 17.0 |

## Isolation & Integrity Verification

- **SQLite Zero-Mutation Proof:** `True` (all 7 tables identical before & after load window: `{'local_users': 101, 'profiles': 101, 'user_preferences': 101, 'period_logs': 202, 'symptom_logs': 505, 'ai_conversations': 0, 'ai_messages': 0}`).
- **Mock Groq Routing Proof:** `True` (`60` BioPulse HTTP 200 responses == `+60` requests served by `127.0.0.1:8002`; `0` real Groq calls).
- **Protected Ports 5173 & 8000:** Verified closed/untouched; zero Supabase calls.

## Observed Bottlenecks & Findings

- Single-IP NAT rate-limiting activated as designed: RateLimitMiddleware rejected 5,047 of 5,987 requests (84.3%) with HTTP 429 because all 100 VUs originated from loopback 127.0.0.1 without X-Forwarded-For spoofing (default NAT ceilings: 480 req/min general authenticated, 120 req/min unauthenticated /api/v1/insights/learn, 60 req/min BioPulse POST).
- Zero non-rate-limit server or transport failures (0 HTTP 5xx, 0 other 4xx, 0 timeouts, 0 connection errors) across all 5,987 requests and 940 successful 200 OK responses.
- Single-worker Uvicorn backend CPU averaged 14.0% (peak 60.9%) and RSS memory peaked at 80.5 MB (average 76.2 MB).
- BioPulse mock routing verified end-to-end: 60 HTTP 200 BioPulse responses matched mock Groq /stats delta (+60 requests served by 127.0.0.1:8002; 0 external Groq calls).
- Database immutability during load window: CONFIRMED (0 rows added/deleted across all 7 SQLite tables).
