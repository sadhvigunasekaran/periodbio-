# PeriodBio — Baseline Load Test Summary (100 Virtual Users, 60 Seconds)

## Execution Overview

| Field | Value |
|---|---|
| **Run ID** | `LOAD-20261219-183224` |
| **Environment** | `ISOLATED_LOCAL_SQLITE (MOCK_AI)` |
| **Tool** | Python 3.12 asyncio + httpx.AsyncClient 0.29.0 (zero extra installs; /tmp/periodbio_backend_venv) |
| **Target Backend** | `http://127.0.0.1:8001` (disposable SQLite) |
| **Target Frontend** | `http://127.0.0.1:5174` (local auth) |
| **Local Mock AI** | `http://127.0.0.1:8002` (`local_mock_groq`) |
| **Rate Limiting** | ENABLED (exact production defaults: 120/min general, 15/min biopulse, 20/min auth, 4x NAT IP ceiling) |
| **X-Forwarded-For Spoofing** | Disabled (`127.0.0.1` actual client identity) |
| **Virtual Users** | `100` configured / `100` peak concurrent |
| **Duration** | `60.0s` configured / `60.002s` actual |
| **Pacing (Think Time)** | `0.80s–1.20s` uniform jitter per VU |
| **Total Iterations** | `5,982` |
| **Started / Ended (UTC)** | `2026-12-19T18:32:25.641774+00:00` → `2026-12-19T18:33:25.643820+00:00` |

## Throughput & Reliability

| Metric | Value |
|---|---:|
| Total Requests Completed | **5,982** |
| Actual Throughput (RPS) | **99.70 req/s** |
| Successful Responses (`2xx`) | 924 (15.40 req/s) |
| Failed / Non-`2xx` Responses (Total) | 5,058 (84.55%) |
| — Rate-Limited (`HTTP 429`) | 5,036 (84.19%) |
| — Other `4xx` | 0 |
| — Server Errors (`5xx`) | 16 |
| — Timeouts | 0 |
| — Connection / Network Failures | 6 |
| Non-Rate-Limit Error Rate | **0.37%** |

### HTTP Status Code Distribution

| Status / Outcome | Count | Share |
|---|---:|---:|
| `200` | 924 | 15.45% |
| `429` | 5,036 | 84.19% |
| `500` | 16 | 0.27% |
| `connection_error` | 6 | 0.10% |

## Response Time Percentiles (ms)

| Cohort | Min | Avg | Median (p50) | p90 | p95 | p99 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|
| **All Requests (5,982)** | 2.42 | 5.06 | 3.25 | 7.21 | 13.36 | 36.59 | 119.98 |
| **Successful `2xx` Only (924)** | 2.95 | 12.65 | 7.48 | 26.42 | 37.50 | 74.19 | 119.98 |
| **Rate-Limited `429` Only (5,036)** | 2.42 | 3.64 | 3.11 | 4.80 | 5.90 | 8.97 | 67.43 |

## Endpoint-Wise Breakdown

| Endpoint | Wt% | Reqs | RPS | `2xx` | `429` | Other Err | Avg (ms) | p95 (ms) | Max (ms) | `2xx` p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `GET /api/v1/insights/today` | 25% | 1,571 | 26.18 | 140 | 1,431 | 0 | 5.00 | 13.26 | 105.66 | 51.25 |
| `GET /api/v1/cycles/calendar` | 15% | 911 | 15.18 | 81 | 829 | 1 | 5.12 | 13.55 | 94.81 | 56.73 |
| `GET /api/v1/symptoms` | 12% | 718 | 11.97 | 72 | 644 | 2 | 5.10 | 13.60 | 87.80 | 43.35 |
| `GET /api/v1/symptoms/analytics` | 10% | 599 | 9.98 | 53 | 546 | 0 | 5.01 | 12.74 | 119.98 | 48.77 |
| `GET /api/v1/insights/nutrition` | 10% | 575 | 9.58 | 64 | 510 | 1 | 5.32 | 16.81 | 112.37 | 44.88 |
| `GET /api/v1/profile` | 8% | 476 | 7.93 | 21 | 439 | 16 | 4.28 | 7.99 | 62.98 | 21.47 |
| `GET /api/v1/cycles/periods` | 5% | 295 | 4.92 | 33 | 262 | 0 | 5.08 | 14.38 | 52.73 | 38.59 |
| `GET /api/v1/insights/learn` | 5% | 263 | 4.38 | 120 | 143 | 0 | 4.12 | 7.07 | 47.54 | 11.21 |
| `POST /api/v1/biopulse/daily-insight` | 5% | 294 | 4.90 | 60 | 232 | 2 | 6.91 | 19.30 | 58.57 | 56.31 |
| `GET /health` | 5% | 280 | 4.67 | 280 | 0 | 0 | 4.95 | 7.73 | 75.15 | 7.73 |

## Process CPU & Memory Telemetry

| Process | Avg CPU % | Peak CPU % | Avg RSS (MB) | Peak RSS (MB) |
|---|---:|---:|---:|---:|
| Isolated FastAPI Backend (`:8001`) | 15.1% | 64.9% | 78.3 | 83.4 |
| Local Mock Groq Server (`:8002`) | 0.1% | 1.0% | 17.0 | 17.0 |

## Isolation & Integrity Verification

- **SQLite Zero-Mutation Proof:** `True` (all 7 tables identical before & after load window: `{'local_users': 101, 'profiles': 101, 'user_preferences': 101, 'period_logs': 202, 'symptom_logs': 505, 'ai_conversations': 0, 'ai_messages': 0}`).
- **Mock Groq Routing Proof:** `True` (`60` BioPulse HTTP 200 responses == `+60` requests served by `127.0.0.1:8002`; `0` real Groq calls).
- **Protected Ports 5173 & 8000:** Verified closed/untouched; zero Supabase calls.

## Observed Bottlenecks & Findings

- Single-IP NAT rate-limiting activated as designed: RateLimitMiddleware rejected 5,036 of 5,982 requests (84.19%) with HTTP 429 because all 100 VUs originated from loopback 127.0.0.1 without X-Forwarded-For spoofing (default NAT ceilings: 480 req/min general authenticated, 120 req/min unauthenticated /api/v1/insights/learn, 60 req/min BioPulse POST).
- Observed 22 non-rate-limit failures (other 4xx=0, 5xx=16, timeouts=0, connection_errors=6, other=0).
- Single-worker Uvicorn backend CPU averaged 15.1% (peak 64.9%) and RSS memory peaked at 83.4 MB (average 78.3 MB).
- BioPulse mock routing verified end-to-end: 60 HTTP 200 BioPulse responses matched mock Groq /stats delta (+60 requests served by 127.0.0.1:8002; 0 external Groq calls).
- Database immutability during load window: CONFIRMED (0 rows added/deleted across all 7 SQLite tables).
