# Sift Evidence & Readiness Audit (`docs/STATUS.md`)

**Last Updated:** 2026-11-30 (Day 18 audit — 4 days before demo)
**Target Demo Date:** Friday, 4 December 2026

Honest tracking of required evidence items. Items without complete verified proof remain explicitly marked **`not done`** until closed.

| Item | Status (`done` / `not done`) | Observed State & Proof (File or Link) |
|---|---|---|
| **CI green on `main`** | **done** | Three consecutive green runs: PR #17 Sharon frontend merged ([Run #46257370597](https://github.com/olatunjitobiloba/Sift/actions/runs/46257370597)), PR #18 demo docs merged ([Run #46279598668](https://github.com/olatunjitobiloba/Sift/actions/runs/46279598668)), PR #19 /api scaffold merged ([Run #46279321825](https://github.com/olatunjitobiloba/Sift/actions/runs/46279321825)). Branch protection enforced (`bypass_actors: []`). |
| **`/api` backend relay** | **scaffold only, demo does not use it** | Merged to `main` via PR #19 (`fdaabb9`). Port `3000`, `/health` returns `{"status":"ok"}`. `docker-compose.yml` removed by Elisha. Test script fixed. Demo flow uses Python agent on port `8765` only. |
| **Web frontend** | **static UI mockup, no live agent calls** | Sharon's `web/App.jsx` (merged PR #17) contains no `fetch`, `axios`, or `localhost:8765` calls. UI is a visual companion only. All demo commands run from terminal. |
| **Eval: keyword vs meaning scores** | **done** | Recorded on 15 lecture notes / 15 queries in [`eval/SPIKE.md`](../eval/SPIKE.md) & [`eval/BASELINE.md`](../eval/BASELINE.md): Keyword strict AND MRR `0.00`, Keyword lenient OR MRR `0.89`, Embedding & Hybrid RRF MRR `0.97`. |
| **2+ real student interviews** | **not done** | `docs/interviews.md` exists but contains only placeholders. Due today (Day 18, 30 Nov). Ask 2 classmates three interview questions and paste verbatim answers. |
| **Dr Comfort's approval in writing** | **not done** | Verbal/relayed approval recorded as ADR 002 in [`docs/DECISIONS.md`](./DECISIONS.md). Written screenshot still pending. |
| **1,000-file search timing (NFR1)** | **done** | Measured 2026-11-27: median `0.023s`, max `0.061s` (`n=20`). Speed only on synthetic `.txt` files. Logged in [`eval/BASELINE.md`](../eval/BASELINE.md). |
| **Fresh-clone test passed** | **done (Toby laptop) / pending (second machine)** | 2026-11-29: clone to working agent in `177s`, all 5 demo queries MRR `1.00`, `21 passed 1 skipped`. Second-machine test pending. |

---

## Team Module Ownership Status

| Owner | Module / Evidence Task | Status | Target File |
|---|---|---|---|
| **Somto** | Branch protection screenshot, CI evidence screenshots | `not done` | [`docs/evidence/`](./evidence/README.md) |
| **Sharon** | UI merged to `main` (PR #17). Static mockup only, no live agent calls. 5 viva lines pending. | `ui merged / viva not done` | `docs/viva/sharon.md` |
| **Philip** | Mobile pairing demo recording + 5 viva lines | `not done` | `docs/viva/philip.md` |
| **Elisha** | `/api` scaffold merged (PR #19). `docker-compose.yml` removed. Test script fixed. 5 viva lines pending. | `api done / viva not done` | `docs/viva/elisha.md` |
| **Tobi** | Local agent, NFR1 timing, ADR 001/002, CI, 5 viva lines done. Interviews still pending. | `done (interviews pending)` | [`docs/viva/tobi.md`](./viva/tobi.md) |
