# Sift Week 13 Demo Script (5 Minutes)

> **Presentation Rule:** Say *"indexing and search run locally on your laptop."* Never claim *"100% private"* or *"100% secure."*

---

## 0. Scope Freeze (What Is In, Experimental, and Out)

- **In Demo (Core Verified):** Folder selection (`POST /folders`), exclusions (`POST /excludes`), keyword search (`GET /search`), pause/resume (`POST /pause`, `POST /resume`), index inspection & erasure (`GET /files`, `DELETE /index`), and mobile phone pairing.
- **Experimental (Labelled Clearly):** Meaning mode (`mode=meaning` / `mode=hybrid`) and audio transcript search — only shown if verified offline on the presenting laptop with cached model weights.
- **Out of Scope (Backlog):** Automated or human-in-the-loop file move suggestions (Issue [#11](https://github.com/olatunjitobiloba/Sift/issues/11), labelled `backlog`). Not included in this demo.

---

## 1. Pre-Flight Checklist (5 Minutes Before Presenting)

1. Confirm port `8765` is free (or run on `8766` if another local bridge occupies `8765`).
2. Start the React Web UI (`cd web && npm run dev -- --port 5173`), open **Settings**, and paste the token from `~/.sift/token` (`$HOME\.sift\token` on Windows). *(Keep `.venv` and `web/node_modules` pre-installed before stepping on stage; `/api` is scaffold-only and does not need to run.)*
3. Confirm the synthetic demo folder [`demo/`](../demo) exists with 9 team-written `.txt`/`.md` files (no personal/private files).
4. Record a 30-second backup screen capture of the working desktop + Expo mobile flow in advance.
5. Keep a mobile hotspot ready in case the demo room Wi-Fi isolates devices on the LAN.

### Service Ports (Zero Conflict)

| Service | Host / Port | Status in Week 13 Demo |
|---|---|---|
| Local Python Agent ([`agent/app.py`](../agent/app.py)) | `http://127.0.0.1:8765` *(or `8766` fallback)* | **Required — runs live** |
| React Web UI (`web/`, Vite) | `http://localhost:5173` *(CORS allowed by agent)* | **Required — live search UI** |
| Express Relay (`api/`, [`api/src/index.ts`](../api/src/index.ts)) | `http://localhost:3000` | **Scaffold only — does not ship/run in demo** ([ADR 003](./DECISIONS.md)) |

---

## 1B. Self-Checking Demo Queries (`demo/queries.json`)

| # | Query String | Expected Target File | Demo Purpose |
|---|---|---|---|
| 1 | `deadlock` | [`os_deadlocks.txt`](../demo/os_deadlocks.txt) | Core live keyword hit & snippet highlight (Step 2) |
| 2 | `Thevenin` | [`circuits_thevenin.txt`](../demo/circuits_thevenin.txt) | Circuit analysis verification |
| 3 | `normal form BCNF` | [`db_normalization.md`](../demo/db_normalization.md) | Markdown `.md` parsing verification |
| 4 | `three-way handshake` | [`networks_tcp_handshake.md`](../demo/networks_tcp_handshake.md) | Multi-word phrase search |
| 5 | `X9Q-409-KZ` | [`lab_codes.txt`](../demo/lab_codes.txt) | **Keyword-only unique identifier hit** (exact alphanumeric token found cleanly by FTS5 keyword mode) |

*Excluded on stage (Step 3):* [`private_budget.txt`](../demo/private_budget.txt) (indexed initially so all 9 files scan, then purged on rescan via `private_*` exclusion while remaining untouched on disk).

---

## 2. Five-Minute Live Walkthrough

### Step 1: Start Agent & Prove Loopback Binding (0:00 – 0:40)
Start the local agent from `agent/`:
```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8765
```
Show the terminal output and run a quick socket check in a second terminal to confirm it listens on `127.0.0.1` only (not `0.0.0.0`):
```powershell
netstat -ano | findstr 8765
curl http://127.0.0.1:8765/health   # expects {"ok":true,"service":"sift-agent"}
```
Grab your token (`$TOKEN = Get-Content $HOME\.sift\token`) and show `GET /search` without the header returns `401 Unauthorized`.

### Step 2: Add `demo/`, Scan, and Search `"deadlock"` (0:40 – 1:30)
1. In the API terminal (since folder selection, exclusions, pause, and delete remain terminal endpoints under code freeze), add the [`demo/`](../demo) folder via `POST /folders`.
2. Trigger Scan (`POST /scan`) and show progress telemetry (`GET /scan/status` -> 9 files indexed).
3. Search **`"deadlock"`** live in the **React Web UI** (`http://localhost:5173` -> calls `GET /search` on `127.0.0.1:8765` with `X-Sift-Token`).
4. Point out the highlighted `deadlock` snippet from `os_deadlocks.txt`, deduplicated to one card per matching file. Also search `"X9Q-409-KZ"` to show exact identifier matching (`lab_codes.txt` only).

### Step 3: Add Exclusion, Rescan, and Verify Removal (1:30 – 2:15)
1. Show `private_budget.txt` currently appears in `"Indexed files"` (`GET /files`).
2. Add exclusion pattern `private_*` (`POST /excludes` with `{"pattern": "private_*"}`).
3. Re-run Scan (`POST /scan`) -> `removed: 1` (`8` remaining).
4. Check `GET /files` and search `"private_demo_marker"`: `private_budget.txt` is gone from SQLite while untouched on disk.

### Step 4: Pause, Refuse Scan, and Resume (2:15 – 2:55)
1. Toggle **Pause** (`POST /pause` -> `{"paused": true}`).
2. Attempt to start a Scan (`POST /scan`): confirm it is refused with **HTTP 409** (`"Indexing is paused"`).
3. Toggle **Resume** (`POST /resume` -> `{"paused": false}`), run Scan (`POST /scan` -> `202 Accepted`), confirming normal operation resumes.

### Step 5: Open "Indexed Files", Delete Index, Verify Zero Results (2:55 – 3:35)
1. Open the **Indexed files** view (`GET /files`) showing all 8 remaining demo notes.
2. Click **Delete index** (`DELETE /index`).
3. Re-run the `"deadlock"` search and inspect `GET /files`: confirm **zero results** immediately, while files on disk inside `demo/` remain untouched.

### Step 6: Mobile Pairing & Search (3:35 – 4:15)
*(Trigger Step 2 scan again if needed before searching from mobile, or present Philip's backup screen recording if demo Wi-Fi blocks peer connections.)*
1. Show one-time pairing code generation and device pairing on the Expo mobile app.
2. Execute a query from the phone and show matching filename and snippet.

### Step 7: CI Gatekeeper & Evaluation Limits (4:15 – 5:00)
1. Open `main` GitHub Actions ([Run #46698348984](https://github.com/olatunjitobiloba/Sift/actions/runs/46698348984), PR [#21](https://github.com/olatunjitobiloba/Sift/pull/21) merged; plus PR [#7](https://github.com/olatunjitobiloba/Sift/pull/7) & [Run #46183585406](https://github.com/olatunjitobiloba/Sift/actions/runs/46183585406)) and [`docs/CI.md`](./CI.md) showing green `test` checks on `main`, plus PR #16 proving a broken test blocks merge (RED) before fixing (GREEN).
2. Present [`eval/BASELINE.md`](../eval/BASELINE.md) and [`eval/SPIKE.md`](../eval/SPIKE.md), explicitly noting the honest limits below.

---

## 3. Wi-Fi-Off Failure Rehearsal Log

Run the script twice with **Wi-Fi turned off** (or localhost-only isolation) prior to Week 13 presentation:
- **Pass 1 (Local Core Rehearsal — Fresh Clone Verification, 2026-11-29):** Cloned `docs/day17-demo-polish` into an isolated temporary folder (`sift-test`), created a fresh `.venv` and installed `agent/requirements.txt` (`137.39 s` setup on Windows), started `uvicorn` on `127.0.0.1:8766` (automatic fallback around an occupied port `8765`), confirmed `401` on missing token, indexed all 9 `demo/` files, confirmed `"X9Q-409-KZ"` hit only `lab_codes.txt`, verified all 5 queries in `demo/queries.json` hit Rank 1 (`Recall@5 = 1.00`, `MRR = 1.00`, measured **1,535.7 ms total** via `eval/run_eval.py`), verified `private_*` exclusion purged `private_budget.txt` (`8` remaining), confirmed pause refused scan with `409` and resume recovered, and confirmed `DELETE /index` zeroed search hits while leaving files intact on disk (**`demo_steps_s = 29.23 s`**, total end-to-end **`177.53 s`**, `21 passed, 1 skipped` in `pytest`, plus `smoke OK`). Failures/notes: port `8765` conflict required `8766`, and `.venv` creation should be completed before stepping on stage (`137 s` cold setup).
- **Pass 2 (Merged `main` `6081030` Timed Fresh-Clone + Live Web UI Check, 2026-12-01):** Cloned `main` (`2.24 s`), created `.venv` and installed `requirements.txt` (`56.72 s`), ran `pytest -q` (`21 passed, 1 skipped`, `5.04 s`), installed/linted/built `web/` (`24.05 s`, Vite build `784 ms`), booted agent on `127.0.0.1:8765` (`1.83 s`), ran `smoke.py` (`1.77 s`), ran API Steps 1–5 (`6.60 s`, all 5 `demo/queries.json` queries scored `recall@5 = 1.00, MRR = 1.00` in `1,268.5 ms`), and searched `"deadlock"` live in Playwright Chromium against `http://localhost:5173` (`os_deadlocks.txt`, `score 2.06`). **Failures caught & fixed in this branch:** (1) `smoke.py` previously left its temp `n.txt` folder in SQLite `folders` so `GET /files` showed 10 files instead of 9 -> fixed via `DELETE /folders` cleanup in `finally`; (2) sidebar `Settings` link clipped below `800px` viewport height -> fixed via `overflow-y: auto` and tighter sidebar spacing in `web/App.css`.
- **Pass 3 (Team Laptop + Mobile Hotspot Check — Tomorrow Evening):** Run the full walkthrough once with team members driving on the presenting laptop with desktop Wi-Fi toggled off and mobile backup queued.

---

## 4. Honest Limits (Mandatory Disclosure & Limitations Slide)

Use only verified facts in the demo and Limitations slide:

1. **Interviews (Early Signal Only):** 2 Computer Engineering classmates answered via text message (convenience sample, same course, not representative). Do not claim validated demand ([`docs/interviews.md`](./interviews.md)).
2. **Speed vs. Quality Eval Scope:** `NFR1` keyword HTTP search passed `< 2.0 s` at **median `0.0230 s`, max `0.0606 s`** (`n=20`, scan `10.24 s`) on 1,000 synthetic `.txt` files on one machine (not tested on real mixed PDFs/notes or meaning mode at scale). Quality metrics (`Recall@5 = 1.00`, `MRR = 0.89` lenient keyword / `0.97` meaning & hybrid) come from 15 team-written notes and `9` demo files (`1,535.7 ms` HTTP total on 5 queries), so treat them as directional guides only.
3. **Semantic Search & Transcription (Experimental):** Local meaning mode (`mode=meaning` / `mode=hybrid`) re-embeds chunks per query (`412.8 ms/q` warm CPU encode on 63 chunks; downloads ~90 MB weights on first run). Local Whisper transcription has no verified end-to-end audio benchmark in `eval/` yet.
4. **Privacy Boundary (Never Say "100% Private" or "100% Secure"):** Processing stays local by default (`127.0.0.1` binding + `X-Sift-Token` auth), **but SQLite `~/.sift/index.db` is stored unencrypted on disk** (`$HOME/.sift`), and no formal penetration test has been run.
5. **File Moves (`Backlog`):** Human-in-the-loop file move suggestions remain in backlog (Issue [#11](https://github.com/olatunjitobiloba/Sift/issues/11)) and do not ship in this demo.
