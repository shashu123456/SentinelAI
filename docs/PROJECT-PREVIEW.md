# SentinelAI — Project Preview

**One line:** SentinelAI is a deployed application-security scanner that reads one
uploaded file — an OpenAPI spec, a dependency manifest, or source code — and returns
prioritized, reproducible findings with a fix instruction for each.

| | |
|---|---|
| Live web | https://sentinelai-web.vercel.app |
| API health | https://sentinelai-api.vercel.app/api/health — HTTP 200 |
| API version | https://sentinelai-api.vercel.app/api/v1/version |
| Source | https://github.com/shashu123456/SentinelAI |
| CI | v1.4.0 [run 52945976195](https://github.com/shashu123456/SentinelAI/actions/runs/52945976195) on `6ad2a4e` — 9/9; latest docs run [52947582539](https://github.com/shashu123456/SentinelAI/actions/runs/52947582539) on `d544710` — 9/9; earlier: code fix run 44374212731 — 8/8, docs run 44537481731 — 8/8 |

> The health route is `/api/health` (or `/api/v1/health`). `/health` returns 404 —
> verified against the live API on 2027-01-01.
>
> **Current screenshot set:** every recruiter-facing screenshot was recaptured on
> 2027-01-01 from the live deploy at code commit `d544710` (served bundle
> `index-BejgjWRk.js`, identical to the local build). The older `342b29b`/`70c6fef`
> captures are superseded; `landing-before-dark.png` and the badge crops remain only
> as historical evidence in `docs/EVIDENCE-FINAL.md`.

## What it does

- One upload box decides the scanner: the file type selects spec, dependency, or
  SAST analysis — there is nothing to configure and no target URL to enter.
- Every finding carries a severity, a CWE/CVSS-style score, the affected endpoint or
  file, and a concrete remediation instruction rather than a vague warning.
- Results are deterministic: the same file produces the same findings and the same
  risk score, so a re-run is a regression check rather than a gamble.
- Each scan exports as PDF or JSON for sharing or tracking.

### The three scanners

| Scanner | Input it reads | What actually runs |
|---|---|---|
| API spec | OpenAPI/Swagger `.json`, `.yaml`, `.yml` | 26 OWASP API checks (SA-01–SA-26) over API1–API10, each mapped to a CWE; includes mass assignment (CWE-915), state-changing rate-limit review and auth depth checks |
| Dependencies | `requirements.txt`, `package.json`, `pom.xml`, lockfiles | live **OSV.dev** advisories (PyPI, npm, Maven) merged with a curated fallback; findings include an upgrade instruction |
| SAST | one source file, or a project `.zip` | 48 pattern rules: 23 Python, 14 JavaScript, 11 Java, plus 6 Python AST taint-lite rules (TAINT-PY-001–006) |
| AgentGuard (optional probe) | agent endpoint URL + optional auth header | 40 fixed prompt-injection cases in 6 classes, canary verdicts, score/grade and evidence hash; only for endpoints you are authorized to test |

"Source Code" in the UI is the **input** to the SAST scanner. There is no fourth
engine.

## 60-second demo path

1. Open https://sentinelai-web.vercel.app. The landing is light (Periwinkle Bloom)
   by default; the moon/sun button switches themes and the choice is remembered.
2. Click **Try the demo**. This starts a read-only session — no sign-up, no password.
3. You land on **Reports**, which already holds three seeded scans: an API spec
   (`Demo Petstore API`), a dependency manifest (`demo-requirements.txt`) and source
   code (`demo-code.zip`). The KPI strip reads 3 scans / 88 findings / 3 high-risk /
   73 average risk.
4. Open **Demo Petstore API**. The summary shows 4 endpoints, 12 findings and risk
   80 (Critical), then a severity breakdown, a filterable findings list with the fix
   line for each issue, and collapsed technical detail.
5. Go back to **Reports** and press **PDF Report** on any card; **JSON Export** sits
   next to it. The demo is read-only, so the delete/danger zone is hidden.

## What was fixed

The API wraps every JSON response as `{success, data, meta}`, but the frontend
returned that wrapper to its callers: login read `access_token` off the envelope,
`/scans` reached the Reports page as an object rather than a list, and scan detail
lost its findings. `frontend/src/services/api.js` now unwraps once, in a single
`unwrapEnvelope` helper that only fires when `success === true` and the body owns a
`data` key, so payloads that legitimately contain `data` pass through untouched.
That one change restored the demo login, the Reports list and scan detail on the
deployed build (`342b29b`):

| Scan | Kind | Findings | Risk |
|---|---|---|---|
| 4 `Demo Petstore API` | OpenAPI spec | 12 | 80/100 Critical |
| 5 `demo-requirements.txt` | dependency manifest | 74 | 80/100 Critical |
| 6 `demo-code.zip` | source code (SAST) | 2 | 60/100 High |

## Screenshots — recaptured 2027-01-01 (v1.4.0 live build)

Captured full-page from `https://sentinelai-web.vercel.app` at DPR 1 using headless
Chromium over CDP. Live API returned commit `d544710` and the live page served
`assets/index-BejgjWRk.js` (identical to the local build). Anonymous pages were
captured signed out; `/reports`, `/scan/4`, `/scans/new`, `/coverage` and
`/agent-guard` used the read-only demo session (token only in the browser's
`localStorage`). No horizontal scroll on any 390px capture
(`scrollWidth == innerWidth`).

**Landing — desktop (light)**

![Landing page, desktop](screenshots/landing.png)

**Landing — mobile (390px, light)**

![Landing page, mobile](screenshots/landing-mobile.png)

**Landing — dark theme**: `sentinelai-theme=dark` in storage; `data-theme="dark"`.

![Landing page, dark theme](screenshots/landing-dark.png)

**Login — desktop**: sign-in form plus the **Try the live demo** button.

![Login page with demo entry](screenshots/login.png)

**Reports — desktop (1440px)**: three seeded demo scans (3 scans / 88 findings /
3 high-risk / average risk 73), search and kind filter.

![Reports page, desktop](screenshots/reports.png)

**Reports — mobile (390px)**: stacked cards, bottom navigation, no horizontal scroll.

![Reports page, mobile](screenshots/reports-mobile.png)

**Scan detail — desktop (1440px)**: `Demo Petstore API` — 12 findings, risk 80
(Critical), 4 endpoints, fix instruction per finding and collapsed technical detail.

![Scan detail, desktop](screenshots/scan-detail.png)

**Scan detail — mobile (390px)**: same scan at 390px, full page.

![Scan detail, mobile](screenshots/scan-detail-mobile.png)

**New scan — desktop**: one upload box, three scanner tiles, SAST labelled as source code.

![New scan, desktop](screenshots/scans-new.png)

**Coverage — desktop**: what each scanner checks and what is deliberately out of scope.

![Coverage page, desktop](screenshots/coverage.png)

**AgentGuard — desktop (1440px)**: enabled prompt-injection probe page (40 fixed
prompts, 6 injection classes, consent checkbox, target URL + optional auth header).

![AgentGuard page, desktop](screenshots/agent-guard.png)

**AgentGuard — mobile (390px)**: same page at 390px, no horizontal scroll.

![AgentGuard page, mobile](screenshots/agent-guard-390.png)

The `-1440` / `-390` variants (`reports-1440.png`, `reports-390.png`,
`scan-detail-1440.png`, `scan-detail-390.png`, `login-demo-1440.png`) are the same
current captures kept for older links. Historical evidence crops
(`landing-before-dark.png`, `reports-badge-*.png`, and old `beta-dashboard.png`/
`copilot.png`) remain only in `docs/EVIDENCE-FINAL.md`; they are not current-build
screenshots.

## Architecture

```
Browser (React 18 + Vite)
   |
   | HTTPS, JWT bearer token
   v
FastAPI (Python 3.11, SQLAlchemy 2, Pydantic)
   |-- spec scanner      deterministic OWASP API1–API10 rules (26 checks)
   |-- dependency scan   OSV.dev advisories + curated fallback, upgrade guidance
   |-- SAST engine       48 pattern rules + Python AST taint-lite, 200 files / 2 MB cap
   |-- AgentGuard        40-case prompt-injection probe (consent + SSRF guard)
   |-- risk engine       severity + CVSS-style score -> risk level
   `-- report/export     findings -> PDF or JSON
   |
   v
PostgreSQL (Neon in production, SQLite in dev/test)

Frontend and API deploy separately on Vercel; GitHub Actions runs
tests, mypy/ruff/black, CodeQL (python + javascript), Gitleaks,
a Docker build, and a post-deploy smoke test.
```

## Proof

| Evidence | Value |
|---|---|
| CI runs | [52945976195](https://github.com/shashu123456/SentinelAI/actions/runs/52945976195) on `6ad2a4e` — **9/9 green** (backend lint & type check, backend tests, frontend test & build, CodeQL python, CodeQL javascript, secret scanning, scanner benchmark, Docker build, deployment smoke). Earlier: 44374212731 and 44537481731 — 8/8 green |
| Backend tests | 1,166 passed / 2 skipped / 17 deselected in the full local run on 2026-12-31 (`docs/EVIDENCE-FINAL.md` §15); earlier record: 1,090 passed / 2 skipped (`§7`) |
| Frontend tests | 35 passed / 35 (`npm test` in `frontend`, re-run 2026-12-31) and `npm run build` exit 0 |
| Scanner benchmark | 42 of 42 expected findings, 0 false positives (spec 25/25, SAST 10/10, deps 7/7), re-measured 2026-12-31 with `tests/benchmark/run_benchmark.py`; gate 0.90 overall and per class — see `docs/BENCHMARK.md` |
| Live API | Verified 2027-01-01: `/api/health` -> `{"status":"healthy"}`; `/api/v1/version` -> commit `d544710e7bccad261ea140d5d850d456e903f763`, build `d544710`, env production. v1.4.0 code commit `6ad2a4e` verified 2026-12-31; live API commit has since advanced only by docs verification commits |
| Web build | `https://sentinelai-web.vercel.app/` -> HTTP 200; serves bundle `assets/index-BejgjWRk.js`, the same bundle hash as the local `npm run build` |
| HTTP surface | 182 route decorators (`@router.get|post|put|patch|delete`) across the routers in `backend/app/api` |
| Screenshots | 22 files in `docs/screenshots`: 12 primary pages recaptured 2027-01-01 from the live `d544710` build (1440px + 390px, light/dark, incl. `agent-guard.png` and `agent-guard-390.png`), 5 `-1440`/`-390` link aliases, and 5 historical evidence files (`landing-before-dark.png`, two badge crops, old `beta-dashboard.png`/`copilot.png`) |

## Honest boundaries

- **Three scanners only** — API spec, dependencies, SAST. Source code is SAST input,
  not a fourth engine.
- **Rule-based Copilot** — it answers from stored scan results and a rules table.
  There is no hosted LLM and the UI never calls the optional `/ai/*` endpoints.
- **No live-URL scanning** — the tool reads an uploaded file and never sends traffic
  to a host you name.
- **No full-repository scanning** — archives are capped at 200 source files / 2 MB;
  past that a scan returns `partial: true` with scanned/skipped counts.
- **No autofix** — findings include a fix instruction; nothing is patched.
- **AgentGuard is opt-in and scoped** — it sends 40 fixed test prompts to an
  endpoint you confirm you own; private/local targets are blocked by default. It
  is not one of the three static scanners. Live deploy of v1.4.0 verified
  2027-01-01 (page renders after demo login; API routes live; unauthenticated API
  calls return 401).
- The demo account is read-only; organisation/team and Beta routes exist in the app
  but are not part of this demo path.

## Before / after

Before this pass the app defaulted to a dark theme and the hero visual sat inside the
text column, so the page read as a single faint column.

![Landing before, default dark theme](screenshots/landing-before-dark.png)

*Before — capture from commit `87c2968`, default dark theme, 1440x900 viewport.*

![Landing after, bloom-first light theme](screenshots/landing.png)

*After — current live build (`d544710`, bundle `index-BejgjWRk.js`), recaptured
2027-01-01, full page at 1440px: two-column hero with radar panel, white cards on
bloom surfaces, volt only on actions.*
