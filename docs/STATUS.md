# Sift Evidence & Readiness Audit (`docs/STATUS.md`)

**Last Updated:** 2026-12-01 (Day 19 Code Freeze — 3 days before demo)
**Target Demo Date:** Friday, 4 December 2026

Honest tracking of required evidence items. Items without complete verified proof remain explicitly marked **`not done`** until closed.

| Item | Status | Observed State & Proof |
|---|---|---|
| **CI green on `main`** | **done** | Latest: PR #21 merged (`6081030`, [Run #46698348984](https://github.com/olatunjitobiloba/Sift/actions/runs/46698348984)). Branch protection enforced. |
| **`/api` backend** | **deferred — scaffold only (`ADR 003`)** | Merged via PR #19. Port `3000`, `/health` ok. Does not ship in Week 13 demo ([`docs/DECISIONS.md`](./DECISIONS.md) ADR 003); Elisha's unmerged `docker-compose.yml` / `openapi.yaml` held outside `main` under freeze. |
| **Web frontend** | **merged & live-verified on `main`** | Merged via PR #21 (`http://localhost:5173` -> `127.0.0.1:8765`). Sidebar scroll fix + port table added in freeze bugfix PR. |
| **Eval scores** | **done** | [`eval/SPIKE.md`](../eval/SPIKE.md): Keyword lenient MRR `0.89`, Hybrid RRF MRR `0.97`. |
| **2+ real student interviews** | **done — n=2, text, convenience sample** | [`docs/interviews.md`](./interviews.md): Jordell and Feranmi (2026-11-30, text message). Same course — say "early signal from 2 students", not "validated". |
| **Dr Comfort's approval in writing** | **not done** | Verbal approval in ADR 002 ([`docs/DECISIONS.md`](./DECISIONS.md)). Written screenshot pending. |
| **1,000-file timing (NFR1)** | **done** | [`eval/BASELINE.md`](../eval/BASELINE.md): median `0.023s`, max `0.061s` (`n=20`). Synthetic `.txt` files, speed only. |
| **Fresh-clone test** | **done (`main` `6081030`) / pending (2nd machine)** | Pass 2 (2026-12-01 on `main` `6081030`): `git clone` `2.24s`, `.venv` `56.72s`, `pytest` `21 passed 1 skipped` (`5.04s`), `web` lint+build `24.05s`, `smoke.py` `1.77s`, Steps 1–5 API `6.60s` (`MRR 1.00` in `1,268.5ms`), live UI search OK. |
| **Team viva notes (`docs/viva/<name>.md`)** | **1 / 5 done** | Only [`docs/viva/tobi.md`](./viva/tobi.md) exists on `main`. `sharon.md`, `philip.md`, `elisha.md`, `somto.md` still missing. |

---

## Team Module Ownership

| Owner | Task | Status | File |
|---|---|---|---|
| **Somto** | Branch protection screenshot, CI evidence + 5 viva lines | `not done` | [`docs/evidence/`](./evidence/README.md), `docs/viva/somto.md` |
| **Sharon** | UI merged (`web/`), search box wired + verified. 5 viva lines pending. | `ui done / viva not done` | `docs/viva/sharon.md` |
| **Philip** | Mobile pairing backup recording (`docs/evidence/`) + 5 viva lines | `not done` | `docs/viva/philip.md` |
| **Elisha** | `/api` scaffold merged (`ADR 003` deferred for demo). 5 viva lines pending. | `api done / viva not done` | `docs/viva/elisha.md` |
| **Tobi** | Agent, NFR1, ADRs 001–003, CI, viva lines, interviews, live web search fix | `done` | [`docs/viva/tobi.md`](./viva/tobi.md) |
