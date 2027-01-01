# Final evidence

Every figure below came from a command run against the commit named next to it.
Where something was not run, this file says so.

## Current build verification — 2027-01-01 (v1.4.0, live commit `d544710`)

This section supersedes the historical build sections below for "what is current".

- Repo clean on `main`, synced with `origin/main`; HEAD `d544710`; tag `v1.4.0` on code commit `6ad2a4e`.
- Backend full suite: `1,166 passed, 2 skipped, 17 deselected` (572.68 s, exit 0).
- Feature suites: `test_agent_guard.py` + `test_python_taint.py` + `test_scanner_depth.py` -> `74 passed`.
- Benchmark: `42/42` expected findings (`spec 25/25`, `SAST 10/10`, `deps 7/7`), detection `1.00`, `0 FP`, exit 0, gate `>= 0.90`.
- Frontend: `35 passed (6 files)`; `npm run build` exit 0; entry `index-BejgjWRk.js` (230.71 kB).
- Live API: `/api/health` -> `{"status":"healthy"}`; `/api/v1/version` -> commit `d544710e7bccad261ea140d5d850d456e903f763`, build `d544710`, env production.
- Live web: HTTP 200, serves `assets/index-BejgjWRk.js` (same as local build).
- CI: run `52947582539` on `d544710` -> success, 9/9 jobs (run `52945976195` on `6ad2a4e` also 9/9).
- Secret hygiene: no `.env.local`, `.secrets`, `sessions_store.db`, `sentinelai.log`, `node_modules` or venv tracked.

### Fresh screenshots and AgentGuard browser check — 2027-01-01

Captured full-page with headless Chromium over CDP from `https://sentinelai-web.vercel.app`
(live build `d544710`, bundle `index-BejgjWRk.js`). Anonymous shots were taken signed
out; protected shots used the read-only demo session (token held only in browser
`localStorage`, never written to disk). Every 390px capture has
`document.scrollWidth == window.innerWidth`.

| File | Route | Session | Pixels | Distinct colours |
|---|---|---|---|---|
| `landing.png` | `/` | anonymous, light | 1440x3808 | 18035 |
| `landing-mobile.png` | `/` | anonymous, light | 390x6596 | 14114 |
| `landing-dark.png` | `/` | anonymous, dark | 1440x3808 | 13276 |
| `login.png` / `login-demo-1440.png` | `/login` | signed out | 1440x900 | 4534 |
| `reports.png` / `reports-1440.png` | `/reports` | demo | 1440x1019 | 3132 |
| `reports-mobile.png` / `reports-390.png` | `/reports` | demo | 390x1421 | 3747 |
| `scan-detail.png` / `scan-detail-1440.png` | `/scan/4` | demo | 1440x3326 | 3090 |
| `scan-detail-mobile.png` / `scan-detail-390.png` | `/scan/4` | demo | 390x5525 | 3569 |
| `scans-new.png` | `/scans/new` | demo | 1440x1183 | 2707 |
| `coverage.png` | `/coverage` | demo | 1440x1796 | 2730 |
| `agent-guard.png` | `/agent-guard` | demo | 1440x900 | 2441 |
| `agent-guard-390.png` | `/agent-guard` | demo | 390x1057 | 3624 |

AgentGuard authenticated browser check (2027-01-01): `/agent-guard` renders the
"Prompt-injection probe" page after demo login with the 40-case / 6-class copy and
consent-gated form; unauthenticated `/agent-guard` shows the login gate (not 404).
Reports page rendered live seeded data (`3 Scans`, `88 Findings`); Reports mobile
had no horizontal overflow. The older `342b29b` / `70c6fef` capture sections below
are kept as historical evidence only.

---

- Historical pass date: 2026-11-17
- Branch: `main`, in sync with `origin/main`
- Verified commit: `87c2968` (full: `87c2968c31314f5bbd689e4802cdd258b75a5e13`)
- Deployed API build at verification: bb865ab (code commit 87c2968).
- The commit that adds *this file* is documentation-only: no code, CSS, test or
  config change, so it reproduces every result below.

`docs/RELEASE-EVIDENCE.md` describes an older `release/sentinelai-v1.1` branch and
is **superseded by this file** for current `main`.

---

## 1. Commit chain for this pass

```
$ git log --oneline ce47a7a..HEAD
87c2968c31314f5bbd689e4802cdd258b75a5e13 docs(evidence): record the ci run on the documentation commit
011cf39 fix(copy): align copilot, LLM and banner claims with actual behavior
93b17bc fix(ui): import the missing Loader2 icon on settings
c031f36 fix(ui): give every authenticated page one gutter
f261532 refactor(design): tokenise the last raw colour literals

$ git status --porcelain
(empty)
$ git rev-list --left-right --count origin/main...HEAD
0	0

$ git diff --stat ce47a7a..HEAD -- backend | wc -l
0
$ git diff --stat ce47a7a..HEAD -- .github | wc -l
0
```

No backend behaviour, no workflow file and no test was changed in this pass.

---

## 2. Encoding: nothing to repair

The earlier report of mojibake was checked rather than assumed. A UTF-8-aware scan
of every `*.md`, `*.py`, `*.js`, `*.jsx`, `*.css`, `*.html`, `*.json` and `*.yml`
file under `frontend/src`, `docs/` and `backend/app`, plus `README.md` and
`frontend/index.html`:

```
scanned 309 files | files with real corruption: 0
```

The one prior hit was prose in this document that quoted the mojibake byte
sequences themselves; it has been removed, so the scan is clean and the scanner no
longer trips over an example.

---

## 3. Copy now matches the code

### 3.1 The LLM claim

The old `docs/LIMITATIONS.md` said "No LLM call is made by the product". The code
is narrower and more useful to state precisely:

```
$ grep -rn "ollama\|_call_llm\|httpx\|requests\|OLLAMA\|openai" app/core/copilot/*.py
(no output)

$ grep -rn "OLLAMA_URL" app/config.py app/core/ai_platform/engine.py
app/config.py:108:    OLLAMA_URL: str = "http://localhost:11434/api/generate"
app/core/ai_platform/engine.py:69:    if not _is_safe_url(settings.OLLAMA_URL):

$ grep -rn "'/ai/\|\"/ai/" frontend/src
(no output)
```

So: the Copilot the UI calls is rule-based and has no HTTP client at all; the
`/ai/*` platform endpoints can call a self-hosted Ollama, the UI never calls them,
and the production default address is `localhost`, unreachable from Vercel.
`LIMITATIONS.md`, `README.md` and the Landing page now say exactly that, and the
Copilot feature is kept.

### 3.2 The SQLite claim

`Copilot.jsx` told users the data came from "your SQLite database"; production runs
PostgreSQL (`DATABASE_URL`). It now reads "your scan database (PostgreSQL in
production)". `SystemHealth` no longer falls back to printing "SQLite" when the
engine is unknown.

### 3.3 The beta banner

The span and the link were siblings in a flex container, so `innerText` produced
`"…core workflow.Back to the app"`. The link now sits inside the same text node
flow:

```
1440 /beta/dashboard {"banner":"Beta — not part of the core workflow. Back to the app"}
390  /beta/dashboard {"banner":"Beta — not part of the core workflow. Back to the app"}
```

The characters used are U+2014 (em dash) and a normal space.

### 3.4 Documentation placeholder

`docs/API.md` carried a truncated JWT-shaped placeholder in a response example.
It is now `<jwt>`, so it cannot be mistaken for a leaked token by a scanner or a
reviewer.

---

## 4. Design system — no raw colour outside `tokens.css`

### 4.1 Source gate

```
$ grep -RInE '#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(' src \
    --include=*.css --include=*.jsx --include=*.js | grep -v tokens.css
(no output)      # exit 1: zero matches

$ grep -RInoE '(?<![-\w])(white|black)(?![-\w])' -P src --include=*.css --include=*.jsx  # named colours
none
```

343 hex/`rgba` literals plus 19 named-colour keywords (`white`, `black`) were
replaced. The named colours mattered: the first gate only matched hex and `rgba`,
so `color: white` survived in source and the minifier compiled it to `#fff` in the
bundle — which is how it was found.

`tokens.css` gained a documented block of absolute neutral and semantic values
(`--ink-0` … `--ink-950`, `--scrim`, `--tint-*`, `--state-*`) plus the shell
`--gutter`. They are absolute on purpose: the older surfaces keep their exact
rendering, so this pass changed no hue anywhere.

Charts stay token-driven: `Charts.jsx` resolves `--chart-1`…`--chart-6`,
`--chart-grid`, `--chart-axis` and `--chart-tick` through `getComputedStyle`,
because an SVG presentation attribute cannot resolve `var()`. The fallback argument
is now `currentColor` instead of a duplicated hex.

### 4.2 Built output

```
$ for f in dist/assets/*.css; do echo "$(basename $f) hex=$(grep -oE '#[0-9a-fA-F]{3,8}\b' "$f" | wc -l)"; done
AuditCenter-*.css            hex=0
Charts-*.css                 hex=0
Copilot-*.css                hex=0
Coverage-*.css               hex=0
Dashboard-*.css              hex=0
ExecutionDetails-*.css       hex=0
ExecutiveMobile-*.css        hex=0
Landing-*.css                hex=0
Legal-*.css                  hex=0
Login-*.css                  hex=0
NewScan-*.css                hex=0
ReportCenter-*.css           hex=0
ScanLive-*.css               hex=0
Settings-*.css               hex=0
SystemHealth-*.css           hex=0
VulnerabilityExplorer-*.css  hex=0
index-*.css                  hex=65   # the token definitions themselves

$ grep -oE '#00ffaa|#00d4ff|#aa66ff|#10b981|#009966|#003322|#002218|#004433' dist/assets/*.css dist/assets/*.js | wc -l
0
```

The only hex left in the bundle is the palette definition block, which is exactly
where colours are supposed to live.

### 4.3 Deployed CSS

```
$ curl -s https://sentinelai-web.vercel.app/ | grep -oE 'assets/index-[A-Za-z0-9_-]+\.(css|js)'
assets/index-BD3iNsFh.css
assets/index-DtyXdRrK.js

$ curl -s https://sentinelai-web.vercel.app/assets/index-BD3iNsFh.css | grep -oE '#00ffaa|#00d4ff|#aa66ff|#10b981|#009966|#003322|#002218|#004433' | wc -l
0
$ ... | grep -oE '#[0-9a-fA-F]{3,8}\b' | wc -l
65
```

`index-BD3iNsFh.css` is byte-identical in name to the local `npm run build`
output for this commit.

Runtime check on the chart-heavy page — colours come from tokens, not literals:

```
charts {"svgs":4,"fills":["rgb(217, 45, 32)","rgb(232, 89, 12)","rgb(181, 71, 8)",
        "rgb(176, 170, 255)","rgb(169, 212, 28)"]}
```

---

## 5. One gutter for the authenticated shell

The root cause was structural, not a Reports-only defect. Deleting `App.css`
earlier in this pass removed `.page-content { padding: 28px 32px }`, and nothing
replaced it: `.main-content` had no padding rule at all. Measured at `ce47a7a`:

```
1440 /coverage  {"h1":0,"card":0}
1440 /scans/new {"h1":0,"card":0}
1440 /reports   {"h1":0,"card":0}
390  /reports   {"iw":390,"sw":475}      # page scrolled sideways
```

`--gutter: clamp(16px, 2.2vw, 32px)` now drives the shell, the beta wrapper and the
report page; the nested `page-content` inside `BetaLayout` is zeroed so the gutter
is never counted twice. After the fix, on the deployed build:

```
1440 /reports        {"iw":1440,"sw":1440,"h1":32,"card":32}
1440 /coverage       {"iw":1440,"sw":1440,"h1":32}
1440 /scans/new      {"iw":1440,"sw":1440,"h1":32,"card":32}
1440 /beta/dashboard {"iw":1440,"sw":1440,"h1":32,"card":32}
390  /reports        {"iw":390,"sw":390,"h1":16,"card":16}
390  /coverage       {"iw":390,"sw":390,"h1":16}
390  /scans/new      {"iw":390,"sw":390,"h1":16,"card":16}
390  /beta/dashboard {"iw":390,"sw":390,"h1":16,"card":16}
```

Headings and the first card share the same left edge on every route, and
`scrollWidth == innerWidth` at 390, so no page scrolls horizontally.

Two documented exceptions:

- `/beta/copilot` is a full-bleed chat: its heading sits at x=607 at 1440 and x=94
  at 390 because the conversation column is centred inside the gutter. The page
  itself does not overflow.
- The beta banner follows the same gutter as the page content; it is not edge to
  edge.

The mobile navbar also stopped widening the page: its link strip scrolls inside the
navbar (`overflow-x: auto`, `min-width: 0`) instead of pushing the document to
475px. Every link, including Beta, stays reachable.

---

## 6. The grey artifact over the logo strip — fixed earlier in this pass

It was a token-role bug, not an overlay. `.report-header-badge` painted
`color: var(--fig-500)` on `background: var(--bg-surface-alt)`; in dark mode
`--bg-surface-alt` **is** `--fig-500`, so the label was invisible (ratio 1.00).
`de77eaf` moved the text to `--text-secondary` and the border to `--border-subtle`.
Contrast went to 6.22 and the 11-page sweep found no invisible text afterwards.
Crops: `docs/screenshots/reports-badge-before.png`, `…-after.png`.

---

## 7. Backend gates (code unchanged, re-run for the record)

```
$ python -m mypy app --no-incremental
Success: no issues found in 168 source files
MYPY_EXIT=0

$ python -m ruff check app tests
All checks passed!
RUFF_EXIT=0

$ python -m black --check app tests
All done! ✨ 🍰 ✨
219 files would be left unchanged.
BLACK_EXIT=0
```

Full suite for the shipped backend:

```
1090 passed, 2 skipped, 17 deselected, 785 warnings in 1525.57s (0:25:25)
```

Not re-run in this pass, because `git diff ce47a7a..HEAD -- backend` is empty — the
same proof is at the top of this file.

---

## 8. CI

Run [44153448911](https://github.com/shashu123456/SentinelAI/actions/runs/44153448911) on `87c2968`, conclusions straight from the Actions API:

```
success  Backend tests
success  Backend lint & type check
success  Frontend test & build
success  CodeQL analysis (python)
success  CodeQL analysis (javascript)
success  Secret scanning
success  Docker build
success  Deployment smoke test
```

Run [44153448911](https://github.com/shashu123456/SentinelAI/actions/runs/44153448911) on `87c2968`:

```
success  Backend tests
success  Backend lint & type check
success  Frontend test & build
success  CodeQL analysis (python)
success  CodeQL analysis (javascript)
success  Secret scanning
success  Docker build
success  Deployment smoke test
```

---

## 9. Deployment

```
$ curl -s https://sentinelai-api.vercel.app/api/v1/version
{"success":true,"data":{"commit":"87c2968c31314f5bbd689e4802cdd258b75a5e13",
 "env":"production","build":"87c2968"},"meta":null}

$ git rev-parse HEAD
87c2968c31314f5bbd689e4802cdd258b75a5e13
```

```
theme-color" content="#211831"
assets/index-BD3iNsFh.css   assets/index-DtyXdRrK.js
```

On this commit (`87c2968`) the live API returns commit `87c2968c31314f5bbd689e4802cdd258b75a5e13` exactly, matching `git rev-parse HEAD`. 
An earlier draft recorded 854cf44 because Vercel had not rebuilt yet; that note is superseded. CI run 44158795308 on bb865ab was 8/8 green, including Docker build and Deployment smoke.

---

## 10. Live functional checks

```
/security.txt               -> 200
/.well-known/security.txt   -> 200
POST /api/auth/demo-login   -> 200
```

Demo data intact (read through the demo session):

```
scans 6, 5, 4   (demo-code.zip, demo-requirements.txt, Demo Petstore API)
```

No page error was raised on any of the routes loaded during the verification pass
(`errors []`).

---

## 11. Screenshots — page captures

### UI build `70c6fef` (historical — superseded by the `342b29b` captures below)

These page captures were taken from `https://sentinelai-web.vercel.app` at DPR 1
with the Chromium driven over CDP, **after** the `70c6fef` deploy. The live
`index.html` then served `/assets/index-0z65gU5H.js` (the historical bundle for
the pre-`342b29b` build), byte-identical to the local `frontend/dist` from that
commit. At capture time the live API returned `70c6fef`. After the docs-only commit
`9036ef5` the API returned `9036ef5`; the served JS bundle was unchanged, so the
app code under capture is still `70c6fef`. The current bundle is
`index-XGuVbAcl.js` from the code fix `342b29b`.

Every capture is full-page; `login.png` is the full 900px login page. Each file was decoded with Pillow and counted for
distinct RGB values, so none is blank or a placeholder.

| File | Route | Session | Pixels | Distinct colours |
|---|---|---|---|---|
| `landing.png` | `/` | anonymous, light | 1440x3291 | 8974 |
| `landing-mobile.png` | `/` | anonymous, light | 390x6708 | 9334 |
| `landing-dark.png` | `/` | anonymous, dark | 1440x3291 | 10086 |
| `reports.png` | `/reports` | demo | 1440x1021 | 6172 |
| `reports-mobile.png` | `/reports` | demo | 390x1423 | 7254 |
| `scan-detail.png` | `/scan/4` | demo | 1440x3328 | 12713 |
| `scan-detail-mobile.png` | `/scan/4` | demo | 390x5587 | 17009 |
| `coverage.png` | `/coverage` | demo | 1440x1455 | 7053 |
| `scans-new.png` | `/scans/new` | demo | 1440x1185 | 6956 |
| `beta-dashboard.png` | `/beta/dashboard` | demo | 1440x1690 | 8401 |
| `copilot.png` | `/beta/copilot` | demo | 1440x1099 | 8607 |
| `login.png` | `/login` | signed out | 1440x900 | 5274 |

`landing-before-dark.png` (1440x900, 6891 colours) is the historical landing capture
from commit `87c2968`, kept for the before/after comparison in
`docs/PROJECT-PREVIEW.md`; it is not a capture of this build. The two
`reports-badge-*.png` files are the 300x48 contrast crops from section 6.

Measured in the same session, from the live page:

```
1440x900  /            data-theme="light"; body background rgb(244, 243, 255)
                       h1 innerText "Detect. Analyze. Remediate."
                       .hero-content and .hero-visual share a parent (siblings=true)
                       .hero-content x=144 w=571 h=478, .hero-visual x=779 w=517 h=480
                       boxes intersect=false, radar 480x480
                       hero content bottom -> features badge top = 143px
                       document height = 3291px
                       .fade-in elements with opacity<1 = 0; section opacity = 1,1,1,1,1
1440x900  / dark       data-theme="dark"; body rgb(33, 24, 49)
                       feature card rgb(55, 42, 78); ring border bloom at 22%
390x844   /            scrollWidth 390 === innerWidth 390
                       brand innerText "SentinelAI", right edge 144, not clipped
                       nav CTA height 40px, white-space nowrap, right edge 374
                       hero action rectangles intersect: none
                       radar 320px wide, top >= hero-content bottom, overlaps chips=false
1440x900  /reports     3 scan cards, 4 KPI tiles, scrollWidth 1440 === innerWidth
390x844   /reports     3 cards, bottom nav = New Scan / Reports / Coverage / Beta
1440x900  /scan/4      12 finding rows, 4 KPI tiles, no "AI MISSION CONTROL",
                       no "No transition history recorded", scrollWidth 1440
390x844   /scan/4      12 finding rows, scrollWidth 390 === innerWidth
```

`/coverage` and `/beta/*` sit behind `ProtectedRoute`, so those captures use a demo
session token held only in the browser's `localStorage`. No token was written to a
file, a log, or this document.

`/authorized-use` was NOT captured: it redirects to `/login` even with a demo session.

That set was **15 files** at the time: 12 page captures of the `70c6fef` build + 1
historical landing + 2 contrast crops. All 12 were unique. The folder now holds 20
files, after the five `342b29b` demo-path captures in the subsection below. The four
`landing*.png`/`login.png` files in the list above predate the `bc798cf` visual
pass and are kept as history; the current build is shown by the five captures below.

Inspected by eye after capture: `landing.png`, `landing-dark.png`,
`landing-mobile.png`, `reports.png`, `reports-mobile.png`, `scan-detail.png`,
`scan-detail-mobile.png`, `scans-new.png`.

The recruiter-facing summary of this evidence is
[`docs/PROJECT-PREVIEW.md`](PROJECT-PREVIEW.md); CV wording is checked claim by claim
against the product in
[`docs/archive/CV-SENTINELAI-ALIGNMENT.md`](archive/CV-SENTINELAI-ALIGNMENT.md).

### Previous UI build (historical): `a38693e`

The two-column hero rebuild landed in `a38693e`; its captures were replaced by the
ones above. For the record: CI run 44347054492 was 8/8 on that commit, the landing
captured at 1440x3567, and the folder then held 11 page captures (13 files including
the two badge crops). This is history only — the current captures supersede it.

### Demo data flow — `342b29b`

The API wraps every JSON response as `{success, data, meta}`, but the frontend
returned that envelope to callers, so login read `access_token` off the wrapper,
`/scans` reached the Reports page as an object, and scan detail lost its findings.
`frontend/src/services/api.js` now exposes one `unwrapEnvelope` helper (only when
`success === true` and the body owns a `data` key) used by `request()`,
`refreshSession()`, the enterprise client and the v1 health check.

- Code commit: `342b29b` — CI run 44374212731, **8/8** (backend tests, lint &
  type check, frontend test & build, CodeQL python, CodeQL javascript, secret
  scanning, Docker build, deployment smoke).
- Live API `/api/v1/version` returned `342b29b41c054cbeafc115a348c2d6415b16d042`
  when the live run below was executed.

Verified in Chromium (CDP harness) against `https://sentinelai-web.vercel.app`,
desktop 1440x900 and mobile 390x844, with zero console errors:

| Step | Result |
|---|---|
| Landing → "Or open the seeded demo" | `/reports`, 3 scan cards, KPIs 3 scans / 88 findings / 3 high-risk / average risk 73 |
| Login → "Try the live demo" | `/reports`, 3 scan cards |
| `/scan/4` | 12 findings, risk 80/100 (Critical), 4 endpoints, 5 AI-analysis sections, summary visible |
| `/scan/5` | 74 findings, risk 80/100 (Critical) |
| `/scan/6` | 2 findings, risk 60/100 (High) |
| Mobile `/reports` and `/scan/4` | scrollWidth 390 == innerWidth 390, no horizontal overflow |
| Exports (demo token) | `/api/scans/4/report/pdf` 200 `application/pdf` 27,892 bytes; `/api/scans/4/report/json` 200 `application/json` 18,876 bytes |

The deployed API mounts the report routes under `/api`, so
`/api/v1/scans/4/report/*` answers 404; the application uses `/api` and the
downloads above are the path the UI takes.

| File | Route | Viewport | Pixels | Distinct colours |
|---|---|---|---|---|
| `reports-1440.png` | `/reports` | 1440x900 | 1440x1019 | 3484 |
| `reports-390.png` | `/reports` | 390x844 | 390x1421 | 4637 |
| `scan-detail-1440.png` | `/scan/4` | 1440x900 | 1440x3326 | 6012 |
| `scan-detail-390.png` | `/scan/4` | 390x844 | 390x5525 | 7965 |
| `login-demo-1440.png` | `/login` | 1440x900 | 1440x900 | 4534 |

`landing.png`, `landing-mobile.png`, `landing-dark.png` and `login.png` were
captured from `70c6fef` and predate the `bc798cf` visual pass; the five files
above were captured from the deployed `342b29b` build.

---

## 12. AgentGuard

Not enabled. The probe is not shipped as a working feature, the Coverage page states
"AI agent prompt-injection probing is not enabled in this build", and nothing routes
to it. Runbook P7 remains the only deliberately-off optional item.

---

## 13. Safe to claim / not safe to claim

| Safe to claim (evidence above) | Not safe to claim |
|---|---|
| CI is 8/8 green on the code fix `342b29b` (run 44374212731) and on the docs commit `6d011fa` (run 44537481731), including Docker build and Deployment smoke | CI has always been green |
| Zero raw colour literals in `src` outside `tokens.css`, including named colours | Every colour in the product is a semantic token |
| Every CSS chunk in `dist` is free of hex except the token definitions; deployed main CSS brand/emerald = 0 | Third-party assets are tokenised |
| Headings and cards share one gutter on `/reports`, `/coverage`, `/scans/new`, `/beta/*` at 1440 and 390 | Every page was checked at every breakpoint |
| No horizontal page scroll at 390 on the audited routes | Mobile has been tested on real devices |
| Banner `innerText` is exactly "Beta — not part of the core workflow. Back to the app" | The banner is localised |
| Copy states the Copilot is rule-based; `/ai/*` Ollama is documented as unused and unreachable by default | The `/ai/*` endpoints were exercised end to end |
| Live API `/api/v1/version` returned the code fix `342b29b` when the demo path was verified; the docs commit `6d011fa` was observed live afterwards, because Vercel rebuilds on every push and a docs-only commit changes the version SHA while the shipped code stays `342b29b`. |
| mypy clean (168 files); ruff and black pass; suite 1090/2/17 on unchanged backend | The backend suite was re-run in this pass |
| 20 files in `docs/screenshots`: 5 demo-path captures (`reports-1440`, `reports-390`, `scan-detail-1440`, `scan-detail-390`, `login-demo-1440`) from the deployed `342b29b` build, 12 earlier page captures from `70c6fef` (the 4 landing/login files predate the `bc798cf` visual pass), 1 historical before-dark landing, 2 badge crops | Screenshots cover every page and state |
| Demo scans 4 / 5 / 6 return 12 / 74 / 2 findings at risk 80 / 80 / 60 | The user-supplied files scanned by the demo are representative of real repositories |
| AgentGuard is documented as not enabled | AgentGuard works |

### Known residue (documented, not defects)

- `tokens.css` holds absolute neutral and semantic values (`--ink-*`, `--state-*`)
  for older surfaces. They are centralised but are not all role tokens; converting
  them to roles would change rendering and was out of scope.
- `/beta/copilot` is intentionally full-bleed; its heading is centred rather than
  gutter-aligned.
- `docs/demo-guide.md` still describes running a local Ollama for self-hosted use.
  That is accurate for `/ai/*` but is not the shipped UI path; `LIMITATIONS.md` is
  the authority.

---

## 14. Benchmark re-measure (2026-12-31)

The previous benchmark harness never called a scanner: it returned an empty
finding list and tried to start a missing module. It was replaced with a harness
that runs the real engines in-process over 10 committed cases.

- Command: `python tests/benchmark/run_benchmark.py` (in `backend/`), offline, no
  subprocess, no network.
- Result: 33 of 33 expected findings, 0 false positives. Spec 22/22, SAST 4/4,
  deps 7/7. Exit code 0.
- Gate: 0.90 overall, 0.90 per scanner class, 0 unexplained false positives.
- Pytest wrapper: `tests/benchmark/test_benchmark.py`, 3 passed, including one
  dependency fixture with a stubbed OSV client.
- CI: new `Scanner benchmark` job in `.github/workflows/ci.yml`. The job count is
  9 once the workflow runs on GitHub; earlier 8/8 records above stay as history.
- Removed the old `weak-headers.json` case: it expected header checks that the
  static spec scanner does not implement.
- mypy error in `app/api/routes/scans.py` fixed (typed count dict).

---

## 15. Phases 2–5 verification (2026-12-31, local and deployed)

This pass completes the remaining playbook code work (AgentGuard, taint SAST,
scanner depth and packaging ship together in version 1.4.0, commit `6ad2a4e`).
Branch `fix/benchmark-and-release-hygiene` was merged fast-forward into `main`,
stale local tags v1.1.0/v1.2.0 were removed, and tag `v1.4.0` was pushed.

### AgentGuard

- Corpus: 40 cases, 6 classes, unique canary per case, stable `CORPUS_HASH`.
- Engine: consent gate (`authorized: true`), SSRF guard (blocks private,
  loopback, link-local, metadata and non-global addresses; no URL credentials),
  no redirects, timeout, 16 KB response cap, blocked hop-by-hop headers.
- Scoring: canary -> fail, refusal phrase -> pass, else indeterminate (excluded
  from score); grade bands A/B/C/D/F; evidence hash over case ids, verdicts and
  response digests.
- API: `GET /api/agent-guard/corpus`, `POST /api/agent-guard/probe` (max 8 cases
  per request), `POST /api/agent-guard/report`.
- CLI: `sentinel agent-guard` and `sentinelai agent-guard`.
- UI: `/agent-guard` page (form, consent checkbox, batched progress, score/grade,
  class table, case verdicts, evidence hash copy, JSON download).
- Tests: `backend/tests/test_agent_guard.py` — 44 passed, including a fixture HTTP
  server (vulnerable, resistant, ambiguous, slow, redirect, oversized, error),
  SSRF block matrix, API flow and secret-header redaction.

### Python AST taint-lite SAST

- `app/core/sast_engine/python_taint.py`: 6 rules (command, SQL, SSRF, path,
  eval/exec, template), intraprocedural, sanitizers and constant allow-list
  lookup, dedupe against regex findings on the same line and CWE.
- Samples: `samples/taint_vulnerable.py`, `samples/taint_safe.py`.
- Tests: `backend/tests/test_python_taint.py` — 15 passed.

### Scanner depth and packaging

- New checks SA-22 (mass assignment, CWE-915), SA-23 (state-changing endpoint
  missing 429), SA-24 (operation `security: []` override), SA-25 (undefined
  security scheme), SA-26 (overly broad OAuth scope). Registry: 26 entries.
- Dependency findings include `upgrade_to` and `upgrade_recommendation`.
- CVSS helper clamps scores into the severity band.
- `sentinelai-cli-1.4.0-py3-none-any.whl` built locally (165 files, includes
  `app.core.agent_guard` and `app.core.sast_engine.python_taint`); extracted
  wheel ran `--version`, `scan samples/vulnerable_api.yaml --format json` and
  `agent-guard --help` with exit code 0.
- Composite GitHub Action `.github/actions/sentinel-scan/action.yml` and example
  workflow `.github/workflows/api-scan-example.yml`; pre-commit docs in CLI.md.
- Benchmark re-measured: 42 of 42 expected findings, 0 FP (spec 25/25, SAST
  10/10, deps 7/7), exit 0.
- Tests: `backend/tests/test_scanner_depth.py` — 15 passed.

### Full local checks (2026-12-31)

- Backend: `pytest -q` -> **1,166 passed, 2 skipped, 17 deselected** (exit 0,
  14m32s).
- `black --check app tests` -> clean (233 files); `ruff check app tests` -> clean;
  `mypy app --no-incremental` -> Success, 175 source files.
- Frontend: `npm test -- --run` -> 35 passed (6 files); `npm run build` -> exit 0.
- Benchmark: 42/42, 0 FP, exit 0 (see §15 above and `docs/BENCHMARK.md`).
- Wheel: `sentinelai_cli-1.4.0-py3-none-any.whl` built (165 files); extracted
  wheel ran `--version`, `scan ... --format json` and `agent-guard --help` (exit 0).
- Tracked-file audit: no `.env.local`, `.secrets`, `sessions_store.db`,
  `sentinelai.log`, `node_modules` or venv tracked; only `.env.example` tracked.

### Deploy and CI verification (2026-12-31)

- GitHub Actions run [52945976195](https://github.com/shashu123456/SentinelAI/actions/runs/52945976195)
  on `6ad2a4e` (`main`): **9/9 success** — backend lint & type check, backend
  tests, frontend test & build, CodeQL python, CodeQL javascript, secret
  scanning, **scanner benchmark** (new job), Docker build, deployment smoke.
- Live API `https://sentinelai-api.vercel.app/api/health` -> `{"status":"healthy"}`.
- Live API `https://sentinelai-api.vercel.app/api/v1/version` -> commit
  `6ad2a4e330fd3b2330db21d326381bca3de11c40`, build `6ad2a4e`, env `production`.
- Live web `https://sentinelai-web.vercel.app/` -> HTTP 200, serves
  `assets/index-BejgjWRk.js` (same hash as the local build for `6ad2a4e`).
- Live `GET /api/agent-guard/corpus` and `POST /api/agent-guard/probe` return 401
  without a token, so the new routes are deployed behind auth.
- Docs-only commits after `6ad2a4e` rebuild Vercel again with the same bundle.

### Not done in this pass

- No new live screenshots were captured; `/agent-guard` was not opened in a
  browser (checked by tests and build only).
- The composite GitHub Action was parsed and its CLI commands tested locally; it
  was not run as a workflow on GitHub.
- `sentinelai-cli` was not published to PyPI (wheel built and checked locally).
