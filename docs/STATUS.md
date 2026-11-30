# Sift Evidence & Readiness Audit (`docs/STATUS.md`)

**Last Updated:** 2026-11-30 (Day 18 — 4 days before demo)
**Target Demo Date:** Friday, 4 December 2026

Honest tracking of required evidence items. Items without complete verified proof remain explicitly marked **`not done`** until closed.

| Item | Status | Observed State & Proof |
|---|---|---|
| **CI green on `main`** | **done** | Three consecutive green runs: PR #17 ([Run #46257370597](https://github.com/olatunjitobiloba/Sift/actions/runs/46257370597)), PR #18 ([Run #46279598668](https://github.com/olatunjitobiloba/Sift/actions/runs/46279598668)), PR #19 ([Run #46279321825](https://github.com/olatunjitobiloba/Sift/actions/runs/46279321825)). Branch protection enforced. |
| **`/api` backend** | **scaffold only, demo does not use it** | Merged via PR #19. Port `3000`, `/health` ok. `docker-compose.yml` removed. Test script fixed. |
| **Web frontend** | **search box wired to agent (Day 18)** | `web/App.jsx` updated: search box calls `GET /search?q=...` on agent at `127.0.0.1:8765` with `X-Sift-Token` header. CORS enabled on agent. |
| **Eval scores** | **done** | [`eval/SPIKE.md`](../eval/SPIKE.md): Keyword lenient MRR `0.89`, Hybrid RRF MRR `0.97`. |
| **2+ real student interviews** | **done — n=2, text, convenience sample** | [`docs/interviews.md`](./interviews.md): Jordell and Feranmi (2026-11-30, text message). Both reported file-search pain. Both raised privacy unprompted. Same course — not representative. Say "early signal from 2 students", not "validated". |
| **Dr Comfort's approval in writing** | **not done** | Verbal approval in ADR 002 ([`docs/DECISIONS.md`](./DECISIONS.md)). Written screenshot pending. |
| **1,000-file timing (NFR1)** | **done** | [`eval/BASELINE.md`](../eval/BASELINE.md): median `0.023s`, max `0.061s` (`n=20`). Synthetic `.txt` files, speed only. |
| **Fresh-clone test** | **done (Toby laptop) / pending (second machine)** | 2026-11-29: clone to working agent `177s`, all 5 demo queries MRR `1.00`, `21 passed 1 skipped`. |

---

## Team Module Ownership

| Owner | Task | Status | File |
|---|---|---|---|
| **Somto** | Branch protection screenshot, CI evidence | `not done` | [`docs/evidence/`](./evidence/README.md) |
| **Sharon** | UI merged, search box wired. 5 viva lines pending. | `ui done / viva not done` | `docs/viva/sharon.md` |
| **Philip** | Mobile pairing recording + 5 viva lines | `not done` | `docs/viva/philip.md` |
| **Elisha** | `/api` merged. 5 viva lines pending. | `api done / viva not done` | `docs/viva/elisha.md` |
| **Tobi** | Agent, NFR1, ADRs, CI, viva lines, interviews — all done. | `done` | [`docs/viva/tobi.md`](./viva/tobi.md) |
