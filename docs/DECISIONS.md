# Sift Architecture Decision Records (ADR)

---

## ADR 003: Week 13 Demo Scope — `/api` Scaffold Deferred & Fresh-Clone Verification

**Date:** 2026-12-01 (Day 19 Code Freeze)  
**Status:** Accepted  
**Deciders:** Olatunji Oluwatobiloba (Product Owner / Local Agent Lead), Elisha Oghweremu (Backend Lead), CPE434 Team 19  

### Decision
1. **Does `/api` ship in the Week 13 live demo? No — scaffold only.**
   - `api/` ([`api/src/index.ts`](../api/src/index.ts), merged via PR #19 on `main`) runs Express/TypeScript on port `3000` with `GET /health` returning `{"status":"ok"}`. PostgreSQL and Redis setup (`docker-compose.yml`) were removed and deferred because Docker is untested and no relay/pairing endpoints are implemented yet.
   - For the 4 Dec demo, all live desktop operations talk directly to the local Python FastAPI agent (`agent/app.py` on `127.0.0.1:8765`, auto-falling back to `8766` if occupied), paired with the React `web/` search UI (`web/App.jsx` wired to `GET /search`) and Philip's mobile backup capture. Keeping `/api` out of the live critical path removes unverified runtime dependencies under code freeze.
2. **Python vs. Node.js for the Local Agent (Summary of ADR 001/002):**
   - The local desktop agent stays **Python 3.10+ (FastAPI + SQLite FTS5)** rather than Node.js so `sentence-transformers` and `faster-whisper` run without Node child-process wrappers, while Node/Express stays limited to the `api/` cloud-relay scaffold.
3. **Fresh-Clone Verification Status:**
   - Passed clean fresh-clone test from the repo on Windows (2026-11-29, recorded in [`docs/DEMO.md`](./DEMO.md) Section 3): clean `.venv` install (`137.39 s` cold), full `demo/` walkthrough (`29.23 s`), total end-to-end `177.53 s`, `21 passed, 1 skipped` in `pytest`, `smoke.py` OK, and `5/5` [`demo/queries.json`](../demo/queries.json) queries hit Rank 1 (`MRR 1.00`, `1,535.7 ms` total). A second team machine clone test including `web/` (`npm ci && npm run dev`) remains logged for tonight's team rehearsal.

---

## ADR 002: Course Stack Approval (Sift Exempt from Java Requirement)

**Date:** 2026-11-15 *(confirmed by lecturer)* · **Recorded:** 2026-11-27  
**Status:** Accepted (Pending written screenshot in `docs/evidence/`)  
**Approved By:** Dr. Comfort Lawal (CPE434 Lecturer) · **Recorded By:** Olatunji Oluwatobiloba  

### Approval Record
- **Date & Channel:** 2026-11-15 — *[Specify exact channel: in person / WhatsApp / email and attach screenshot in `docs/evidence/`]*.
- **Reported Statement:** Relayed by Product Owner on 2026-11-15: *"As long as you use Expo mobile, Express API, and React, it's okay."*
- **What Was Approved:**
  1. **Web Frontend:** React (Vite / TypeScript) — approved.
  2. **Mobile Companion:** React Native (Expo) — approved.
  3. **Backend Relay API:** Express (Node.js) — approved.
  4. **Java Project Requirement:** Java is **not required** for the Sift project codebase.

### Scope Boundaries & Follow-Up Verification
- **Local Desktop Agent Language (`Python`):** Dr. Lawal's phrasing explicitly named React, Expo, and Express. As recorded in ADR 001 below, the team keeps **Python** for the local search agent because `agent/app.py`, 20 automated tests, CI, and `sentence-transformers` are already implemented and verified. Send one quick written confirmation (`"Dr. Comfort, confirming Sift may use React, Expo, Express, and Python with no Java — is that right?"`) before Demo Day (4 Dec) so the viva panel sees Python covered alongside the JS stack.
- **Weekly Lab Exercises (Java Swing):** Separate from the Sift project team deliverable; confirm explicitly with Dr. Lawal whether standalone weekly CPE434 labs still require Java Swing.

---

## ADR 001: Local Agent Runtime & Language Selection (Python vs. Node.js)

**Date:** 2026-11-23  
**Status:** Accepted  
**Deciders:** Olatunji Oluwatobiloba (Product Owner / AI Lead), Sharon Bakare (Scrum Master), CPE434 Team 19  

### Context & Problem Statement
During Sprint 1, the team explored two implementations for the local desktop agent:
1. A Node.js prototype (removed after Sprint 1 decision) using Express and `better-sqlite3`.
2. A Python service (`agent/app.py`) using FastAPI, SQLite with WAL mode, and `pypdf`.

With Sprint 2 introducing local semantic search (vector embeddings via `sentence-transformers`) and local audio transcription (`faster-whisper` quantized int8 models), having two competing codebases introduces technical debt and team confusion. A single language must be pinned for the local agent.

### Decision
The team selects **Python 3.10+ (FastAPI)** for the Sift local agent, while maintaining:
- **Node.js / Express** for the Cloud Relay & Pairing REST API.
- **React (Vite / TypeScript)** for the Web Dashboard.
- **React Native (Expo)** for the Mobile Companion App.

### Rationale
1. **Machine Learning & AI Ecosystem:** Local int8 audio transcription (`faster-whisper` / `CTranslate2`) and sentence embedding models (`all-MiniLM-L6-v2`) run natively in Python with direct C++/PyTorch bindings. Running these models in Node.js requires unmaintained ONNX wrappers or spawning external Python child processes, adding needless process orchestration overhead.
2. **Sprint 1 Investment & Hardening:** The Python agent is already hardened with 17 passing unit/integration tests, SQLite WAL mode, granular per-file commit lock relief on Windows, cooperative thread interruption on pause, timing-safe token authentication, and evaluation harnesses.
3. **Course & Department Approval:** Dr. Comfort Lawal confirmed that the web (React), mobile (Expo), and backend relay (Express) satisfy course requirements, permitting the local AI inference engine to run in Python.

### Consequences
- **Positive:** Maximum performance and lowest latency for local Whisper transcription and vector cosine similarity; clean separation between the heavy local inference engine (Python) and the lightweight client/relay tiers (TypeScript/JavaScript).
- **Negative:** Teammates working on the frontend must have a Python 3.10+ virtual environment on their machine to run the local agent during local end-to-end integration testing. Detailed setup commands and scripts are provided in `README.md` to mitigate this.
