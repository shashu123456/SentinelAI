# SentinelAI — Work Status Report

Date: 2026-12-31
Reference: `SentinelAI_Project_Playbook_10_of_10.md`
Branch: `fix/benchmark-and-release-hygiene`, merged fast-forward to `main` and pushed
Tag: `v1.4.0` on `6ad2a4e`
Version in the tree: **1.4.0**

## 0. Short answer

**All playbook code phases (0–5) are implemented, checked, pushed and deployed.**
CI run 52945976195 on `6ad2a4e` is 9/9 green, the live API serves `6ad2a4e`
(`/api/v1/version`) and the live web serves bundle `index-BejgjWRk.js`. The only
items left are optional polish (new screenshots, a browser check of `/agent-guard`,
running the GitHub Action once, PyPI publish).

| Playbook part | Status |
|---------------|--------|
| Phase 0 — baseline checks and branch | Done |
| Phase 1.1 — benchmark to 0.90 or more | Done: 42/42 findings, 0 FP, gate 0.90, CI job added |
| Phase 1.2 — repo, docs, release hygiene | Done locally except push, deploy verification and new screenshots |
| Phase 2 — AgentGuard prompt-injection probe | Done: corpus, engine, scoring, API, CLI, UI, tests, docs |
| Phase 3 — Python AST taint-lite SAST | Done: 6 rules, dedupe, samples, tests, benchmark case |
| Phase 4 — scanner depth | Done: mass assignment, rate limits, auth depth, upgrade guidance, CVSS band; compliance and scan compare reuse existing enterprise endpoints |
| Phase 5 — CLI wheel, GitHub Action, pre-commit docs | Done locally; not published to PyPI; Action not run on GitHub |
| Section 12 "done forever" | Code items met locally; live deploy items still need the push |

## 1. Checks run and seen (2026-12-31)

| Check | Result |
|-------|--------|
| `tests/benchmark/run_benchmark.py` | exit 0 — 42/42 expected findings, 0 FP (spec 25/25, SAST 10/10, deps 7/7) |
| Full backend suite `pytest -q` | **1,166 passed, 2 skipped, 17 deselected** (exit 0, 14m32s) |
| `tests/test_agent_guard.py` | 44 passed |
| `tests/test_python_taint.py` | 15 passed |
| `tests/test_scanner_depth.py` | 15 passed |
| `black --check app tests` | clean (233 files) |
| `ruff check app tests` | clean |
| `mypy app --no-incremental` | clean (175 source files) |
| Frontend `npm test -- --run` | 35 passed (6 files) |
| Frontend `npm run build` | exit 0 |
| Wheel build `pip wheel --no-deps tools/sentinel_cli` | built `sentinelai_cli-1.4.0-py3-none-any.whl` (165 files); extracted wheel ran `--version`, `scan samples/vulnerable_api.yaml --format json`, `agent-guard --help` (exit 0) |
| GitHub YAML parse | `action.yml`, `api-scan-example.yml`, `ci.yml` load with `yaml.safe_load` |
| Secret scan of tracked files | none of `.env.local`, `.secrets`, `sessions_store.db`, `sentinelai.log`, `node_modules`, venv are tracked; only `.env.example` is tracked; `tools/sentinel_cli/build` is ignored |

## 2. What was added

### Phase 2 — AgentGuard (v1.2.0)

- `backend/app/core/agent_guard/`: `corpus.py` (40 deterministic cases, 6 classes,
  unique canary per case, stable `CORPUS_HASH`), `scoring.py` (verdicts, score,
  grades A–F, evidence hash), `engine.py` (consent gate, SSRF guard, no redirects,
  timeout, 16 KB response cap, blocked hop-by-hop headers, pluggable payload
  field), `models.py`.
- API: `backend/app/api/routes/agent_guard.py` — `GET /api/agent-guard/corpus`,
  `POST /api/agent-guard/probe` (max 8 cases per call for the ~10 s serverless
  budget), `POST /api/agent-guard/report`.
- CLI: `sentinel agent-guard` (`tools/sentinel_cli`) and `sentinelai agent-guard`
  (`backend/app/cli.py`).
- UI: `/agent-guard` page (`frontend/src/pages/AgentGuard.jsx` + CSS), route in
  `App.jsx`, API helpers in `services/api.js`, Coverage page updated.
- Tests: `backend/tests/test_agent_guard.py` (fixture HTTP server for vulnerable,
  resistant, ambiguous, slow, redirect, oversized and HTTP-error targets; SSRF
  block matrix; API flow; secret header not echoed).
- Docs: `docs/AGENT-GUARD.md` rewritten for the shipped feature; LIMITATIONS,
  README, CLI, Coverage, INDEX, CHANGELOG updated.

### Phase 3 — Python AST taint-lite SAST (v1.3.0)

- `backend/app/core/sast_engine/python_taint.py`: TAINT-PY-001 command injection
  (CWE-78), 002 SQL (CWE-89), 003 SSRF (CWE-918), 004 path traversal (CWE-22),
  005 eval/exec (CWE-95), 006 template injection (CWE-1336). Intraprocedural;
  follows assignments, f-strings, `%`, `.format()`, concatenation; sanitizers
  `int`/`float`/`bool`/`len`/`shlex.quote`/`html.escape`/`secure_filename`/UUID
  and constant allow-list lookups.
- Integrated in `scanner.run_sast_scan`; a taint finding replaces a duplicate
  regex finding on the same line and CWE.
- Samples `samples/taint_vulnerable.py` and `samples/taint_safe.py`.
- Benchmark `sast-taint` case (6/6, safe file 0 findings); tests
  `backend/tests/test_python_taint.py` (15 passed).

### Phase 4 — Scanner depth

- **Mass assignment** — SA-22, CWE-915: writable privileged/server-controlled
  request properties (`role`, `is_admin`, `balance`, `owner_id`, ...), skips
  `readOnly: true`; the generic API3 check no longer duplicates these.
- **Rate-limit review** — SA-23: POST/PUT/PATCH/DELETE endpoints without a
  documented 429 (auth endpoints stay with SA-08). Spec-based, documented as such.
- **Auth depth** — SA-24 operation `security: []` disables global security;
  SA-25 security requirement references an undefined scheme; SA-26 overly broad
  OAuth scope. Registry is now 26 entries (SA-01–SA-26).
- **Dependency upgrade guidance** — `DepFinding` exposes `upgrade_to` and
  `upgrade_recommendation` ("Upgrade requests 2.28.0 -> 2.31.0") in the API
  response and reports.
- **CVSS consistency** — `compute_cvss_score` clamps the result into the
  severity band (Critical 9.0–10.0, High 7.0–8.9, Medium 4.0–6.9, Low 0.1–3.9,
  Info 0.0).
- **Compliance mapping and scan compare** — already implemented by the existing
  enterprise endpoints (`/compliance/frameworks`, `/orgs/{id}/compliance`,
  `POST /scans/compare`) and pages; not reworked in this pass.
- Tests: `backend/tests/test_scanner_depth.py` (15 passed).

### Phase 5 — Packaging and delivery

- `tools/sentinel_cli/pyproject.toml`: `sentinelai-cli` 1.4.0 wheel, entry point
  `sentinel`, bundles the backend `app` package so local scan and AgentGuard work
  after install. Not published to PyPI.
- `.github/actions/sentinel-scan/action.yml`: composite action, inputs passed via
  `env:`; `.github/workflows/api-scan-example.yml`: SARIF upload example.
  Pre-commit hook example in `docs/CLI.md`.
- Version 1.4.0 in config, `SENTINEL_VERSION`, `pyproject.toml`, backend CLI,
  `tools/sentinel_cli`, frontend `package.json`/lock, Dockerfile, compose.
- CHANGELOG has `[1.2.0]`, `[1.3.0]`, `[1.4.0]` (2026-12-31).
- Docs archive: 16 superseded strategy/audit/design docs moved to `docs/archive/`
  with an index; `docs/INDEX.md` updated; moved-doc links fixed.

## 3. Pushed, deployed and verified (2026-12-31; refreshed 2027-01-01 in 3c)

- [x] Deleted stale local tags `v1.1.0` and `v1.2.0`; tagged `v1.4.0` on `6ad2a4e`.
- [x] Merged `fix/benchmark-and-release-hygiene` fast-forward into `main`; pushed
  `main`, the branch and tag `v1.4.0`.
- [x] CI run 52945976195 on `6ad2a4e`: **9/9 success**, including the new
  `Scanner benchmark` job. `docs/PROJECT-PREVIEW.md` and `docs/EVIDENCE-FINAL.md`
  record the new run; older 8/8 run records stay as history.
- [x] Live API checked: `/api/health` healthy; `/api/v1/version` returns commit
  `6ad2a4e330fd...`, build `6ad2a4e`; `/api/agent-guard/corpus` and `/probe`
  return 401 without a token (routes live).
- [x] Live web checked: HTTP 200, bundle `assets/index-BejgjWRk.js` matches the
  local build.

## 3b. Remaining optional work

> Updated 2027-01-01: screenshots and the authenticated `/agent-guard` browser
> pass are now **done** (see 3c). Only the three optional items below remain.

- [x] Recapture screenshots from the live deploy (1440 px and 390 px). Done
  2027-01-01 — 12 primary captures refreshed + 2 new AgentGuard shots; see
  `docs/PROJECT-PREVIEW.md` and `docs/EVIDENCE-FINAL.md` current-build section.
- [x] Open `/agent-guard` in the browser against the live deploy to confirm the
  page renders. Done 2027-01-01 after demo login (desktop + 390px, no horizontal
  scroll); unauthenticated route shows login gate, not 404.
- [ ] Run the GitHub Action once on GitHub to confirm the SARIF upload works.
  (Note: the example scans `samples/vulnerable_api.yaml` with `fail-on: high`, so
  its scan step is expected to exit non-zero by design while SARIF uploads.)
- [ ] Optional: publish `sentinelai-cli` to PyPI or attach the wheel to a GitHub
  release. Needs a PyPI token / GitHub release upload; not done.
- [ ] Optional polish: Coverage page fetches rule counts from the backend
  registries instead of static text (the text currently matches the registries:
  40 cases / 6 classes / 6 taint rules / 48 pattern rules). Not done.

## 3c. Independent re-verification — 2027-01-01

- [x] Full backend suite re-run: **1,166 passed, 2 skipped, 17 deselected**
  (572.68 s); targeted AgentGuard/taint/scanner-depth: **74 passed**.
- [x] Benchmark re-run: **42/42 findings, detection 1.00, 0 false positives**,
  exit 0 (gate >= 0.90 per class).
- [x] Frontend `npm test -- --run`: **35 passed (6 files)**; `npm run build`:
  exit 0, entry `index-BejgjWRk.js` (230.71 kB).
- [x] Local `main` clean and synced with `origin/main`; HEAD `d544710`; tag
  `v1.4.0` on `6ad2a4e`.
- [x] CI run 52947582539 on `d544710`: **9/9 success**.
- [x] Live API: `/api/health` healthy; `/api/v1/version` returns commit
  `d544710e7bccad261ea140d5d850d456e903f763` / build `d544710`.
- [x] Live web serves `index-BejgjWRk.js` matching local build; fresh full-page
  screenshots captured 2027-01-01 from live at 1440px and 390px in light/dark
  (landing, login, reports, scan detail, new scan, coverage, AgentGuard).
- [x] Tracked-file check: no `.env.local`, `.secrets`, `sessions_store.db`,
  `sentinelai.log`, `node_modules` or venv tracked.

## 4. Facts to keep honest

- Code commit `6ad2a4e` is deployed. Later docs-only commits rebuild Vercel
  again with the same web bundle.
- AgentGuard tests a fixed 40-case corpus with a phrase-based refusal list;
  unusual refusals become indeterminate. DNS rebinding is not fully prevented.
- Taint analysis is Python-only and intraprocedural; no path-sensitive checks.
- Benchmark is a curated suite of 11 cases; 42/42 does not prove real-world
  coverage.
- The GitHub Action YAML was parsed, not executed on GitHub.
- The wheel was built and checked by extracting it locally; it was not installed
  with `pip install` from PyPI.
