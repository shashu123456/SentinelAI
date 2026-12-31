# SentinelAI — Work Status Report

Date: 2026-12-31
Reference: `SentinelAI_Project_Playbook_10_of_10.md`
Working branch: `fix/benchmark-and-release-hygiene` (local, not pushed at the
time of writing)

This report separates what is done and checked from what still needs doing.

## 0. Short answer: is the playbook complete?

No. The playbook is about 20% done. The repo is not finished.

| Playbook part | Status |
|---------------|--------|
| Phase 0 — baseline checks and branch | Done (branch created, checks run) |
| Phase 1.1 — benchmark to 0.90 or more | Done (33/33, 0 false positives, gate 0.90, CI job added) |
| Phase 1.2 — repo, docs, release hygiene | About 60% done. Version 1.1.0, CHANGELOG and docs index are done. Docs archive, new screenshots, push, tag and live deploy check are not done. |
| Phase 2 — AgentGuard prompt-injection probe | Not started. `backend/app/core/agent_guard/` is empty. Only a draft in `stash@{0}`. |
| Phase 3 — Python AST taint SAST | Not started. `python_taint.py` does not exist. |
| Phase 4 — scanner depth (7 items) | Not started. |
| Phase 5 — CLI package, GitHub Action, frontend polish | Not started. CLI is not on PyPI. |
| Section 12 "done forever" list | Not met. AgentGuard, taint SAST, mass-assignment rule, rate-limit rule, packaged CLI and GitHub Action are all missing. |

Leaving GitHub push, tags and deploy aside, the code work still to do is
Phases 2 to 5. That is the larger part of the playbook (weeks of work).

## 1. Done in this pass

| Item | Evidence |
|------|----------|
| mypy error in `backend/app/api/routes/scans.py` fixed | Per-source finding count is now typed `dict[str, int]` |
| Benchmark harness rebuilt to call the real engines | `backend/tests/benchmark/run_benchmark.py` imports and runs `parse_openapi_spec` + `run_owasp_scan`, `run_sast_scan`, `run_dep_scan` |
| Benchmark suite expanded to 10 cases across all 3 scanners | 8 OpenAPI specs, 1 SAST fixture pair (`fixtures/sast/vulnerable.py`, `safe.py`), 1 dependency manifest (`fixtures/requirements-vulnerable.txt`) |
| Measured benchmark result | 33 of 33 expected findings, 0 false positives, spec 1.00, SAST 1.00, deps 1.00 (run 2026-12-31) |
| Benchmark gate raised | 0.90 overall, 0.90 per scanner class, 0 unexplained false positives |
| Old fake cases removed | `weak-headers.json` removed: it expected runtime header checks the spec scanner cannot do; old harness returned `[]` without calling any engine |
| Mocked OSV test (offline) | `backend/tests/benchmark/test_benchmark.py::test_dep_benchmark_matches_offline_baseline_with_mocked_osv` |
| CI check for the benchmark | New `Scanner benchmark` job in `.github/workflows/ci.yml` (CI job count is now 9) |
| Docs updated with real numbers | `docs/BENCHMARK.md` rewritten, `README.md` benchmark paragraph added |
| Version bumped to 1.1.0 | `backend/app/config.py`, `backend/pyproject.toml`, `backend/app/cli.py`, `tools/sentinel_cli/__init__.py`, `frontend/package.json`, `backend/Dockerfile`, `docker-compose.yml` |
| Changelog cut | `CHANGELOG.md` now has `[1.1.0] — 2026-12-31` with the benchmark, version and mypy entries |
| Separate report | This file |

### Checks run and seen

- `backend/tests/benchmark/run_benchmark.py` -> exit 0, 33/33 findings, 0 FP.
- `pytest tests/benchmark/test_benchmark.py -q` -> 3 passed.
- `mypy app` -> clean (ran after the `scans.py` fix).
- `black --check app tests`, `ruff check app tests` -> clean.
- `pytest tests/test_upload_kinds.py tests/benchmark/test_benchmark.py -q` ->
  27 passed (covers the changed `scans.py` response path).
- Frontend `npm test` -> 35 passed (6 files), after the version bump.

### Not checked / not done in this pass

- No new full backend test run after the benchmark changes. The last full run
  before this pass was 1,090 passed, 2 skipped, 17 deselected. Run it again
  before tagging.
- Committed locally on `fix/benchmark-and-release-hygiene`. No push, tag or
  deploy in this pass. Local tags `v1.1.0` and `v1.2.0` already exist from
  August 2026 and do not point at HEAD; delete or move them before tagging the
  release.
- No live verification of `https://sentinelai-api.vercel.app/api/v1/version`
  against a new commit, because nothing was pushed.
- No new screenshots from the live deploy.
- No docs archive move (48 docs in `docs/` are still in place).

## 2. Remaining playbook work

Ordered by playbook phase. Items in section 1 are done.

### Phase 1 — finish release and hygiene

- [ ] Run the full backend suite (`pytest -q`), frontend tests (`npm test`),
  and `npm run build`; record counts.
- [ ] Review the 9-job CI run after pushing the branch.
- [ ] Commit the branch, merge to `main` (or use it as the release branch).
- [ ] Tag `v1.1.0`, push the tag, wait for Vercel, then record the served
  commit and bundle hash in `docs/PROJECT-PREVIEW.md` and
  `docs/EVIDENCE-FINAL.md`.
- [ ] Update the "8/8" CI mentions in `docs/` to the new job count only after
  the 9-job run is green on GitHub. Do not change historical run records.
- [x] Docs index: `docs/INDEX.md` created.
- [ ] Docs consolidation: create `docs/archive/` and move superseded strategy,
  audit, and spec docs there. Root docs to keep:
  README, LIMITATIONS, ROADMAP, ARCHITECTURE, CLI, API, DEPLOYMENT-GUIDE,
  SECURITY, EVIDENCE-FINAL, PROJECT-PREVIEW, CHANGELOG, BENCHMARK.
- [ ] Recapture screenshots from the live deploy (desktop 1440 px and mobile
  390 px) and replace the old images in `docs/screenshots/`.
- [ ] Confirm `.gitignore` and `git ls-files` still exclude secrets, `.env.local`,
  local DB/log files, virtualenvs and `node_modules`.
- [x] Fix `docs/ROADMAP.md` line about "AI Security Copilot with Ollama
  integration" so it matches the shipped rule-based Copilot.

### Phase 2 — AgentGuard (not started, largest item)

- [ ] `backend/app/core/agent_guard/` is empty on `main`. Only a partial
  `cli.py` / `main.py` wiring exists in `stash@{0}`; do not restore it blindly.
- [ ] Build the 40-case, 6-class corpus with a per-case canary and corpus hash.
- [ ] Build the probe engine: consent gate, SSRF guard (block private,
  loopback, link-local, metadata ranges), no redirects, timeout, size cap,
  rate limit between cases.
- [ ] Scoring: canary present -> fail; refusal without canary -> pass; anything
  else -> indeterminate (excluded from score); grade thresholds; deterministic
  evidence hash over case ids, verdicts and response digests.
- [ ] API route (batched for the Vercel ~10 s budget), CLI command
  `sentinel agent-guard`, UI page/tile, and tests with a fixture HTTP server.
- [ ] Rewrite `docs/AGENT-GUARD.md`; update `docs/LIMITATIONS.md`,
  `docs/CLI.md`, `README.md`, Coverage page text, ROADMAP, CHANGELOG.
- [ ] Release as `v1.2.0`, verify live, record evidence.

### Phase 3 — Python AST taint-lite SAST (not started)

- [ ] Add `backend/app/core/sast_engine/python_taint.py`: sources -> sinks
  with sanitizers, intraprocedural, new rule ids, dedupe against regex hits.
- [ ] Add vulnerable/safe samples, tests, benchmark case; update BENCHMARK and
  LIMITATIONS ("intraprocedural, Python only").
- [ ] Release as `v1.3.0`.

### Phase 4 — Scanner depth (not started; pick in this order)

- [ ] Mass assignment detection as a dedicated rule with CWE-915 (the current
  sensitive-property check partly covers it; the benchmark case exercises it).
- [ ] Rate-limit / abuse-control analysis beyond the existing 429 checks.
- [ ] Dependency upgrade guidance: show `fixed_version` and "upgrade X -> Y"
  in UI and report; semantic version compare.
- [ ] CVSS/severity consistency check across `finding_normalizer` and
  `risk_engine` with documented mapping and tests.
- [ ] Compliance mapping in the Compliance page and report export.
- [ ] Real scan-vs-scan diff for Version Compare.
- [ ] Deeper OpenAPI auth checks: missing `securitySchemes`, global vs
  per-operation security, broad OAuth scopes, API key in query.

### Phase 5 — Delivery and packaging (not started)

- [ ] Package `tools/sentinel_cli` as `sentinelai-cli` (pyproject, entry point
  `sentinel`, wheel, publish or attach to a release). It is not on PyPI.
- [ ] GitHub Action / composite workflow: scan spec, write SARIF, upload to
  Code Scanning; document an example workflow.
- [ ] Optional pre-commit hook docs.
- [ ] Coverage page should derive rule counts from backend registries instead
  of fixed numbers.
- [ ] Frontend polish pass: empty/loading/error states, labels, mobile nav,
  theme persistence; run Vitest and build.

## 3. Facts to keep honest

- AgentGuard is **not enabled**. Do not claim it until Phase 2 ships and is
  verified live.
- The benchmark is measured by the harness in this repo on 10 curated cases.
  It is not a third-party benchmark and does not cover runtime headers.
- CI job count changes from 8 to 9 when the pushed workflow runs. Update docs
  after the green run, not before.
- `docs/PROJECT-PREVIEW.md` live-build record still points to the previous
  deployed commit until a push and Vercel rebuild happen.
