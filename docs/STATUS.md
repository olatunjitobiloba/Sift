# Sift Evidence & Readiness Audit (`docs/STATUS.md`)

**Last Updated:** 2026-12-01 (Day 19 Code Freeze — 3 days before demo)
**Target Demo Date:** Friday, 4 December 2026

Honest tracking of required evidence items. Items without complete verified proof remain explicitly marked **`not done`** until closed.

| Item | Status | Observed State & Proof |
|---|---|---|
| **CI green on `main`** | **done** | Four consecutive green runs on `main`, latest PR #18 ([Run #46279598668](https://github.com/olatunjitobiloba/Sift/actions/runs/46279598668)). Branch protection enforced. |
| **`/api` backend** | **deferred — scaffold only (`ADR 003`)** | Merged via PR #19. Port `3000`, `/health` ok. Does not ship in Week 13 demo ([`docs/DECISIONS.md`](./DECISIONS.md) ADR 003). |
| **Web frontend** | **fixed & wired (PR #21)** | Fixed `r.file` mapping, Settings token + port input, safe JSX snippet highlight, `8765`/`8766` fallback, and ESLint/Vite clean build. Needs PR #21 approval to merge into `main`. |
| **Eval scores** | **done** | [`eval/SPIKE.md`](../eval/SPIKE.md): Keyword lenient MRR `0.89`, Hybrid RRF MRR `0.97`. |
| **2+ real student interviews** | **done — n=2, text, convenience sample** | [`docs/interviews.md`](./interviews.md): Jordell and Feranmi (2026-11-30, text message). Same course — say "early signal from 2 students", not "validated". |
| **Dr Comfort's approval in writing** | **not done** | Verbal approval in ADR 002 ([`docs/DECISIONS.md`](./DECISIONS.md)). Written screenshot pending. |
| **1,000-file timing (NFR1)** | **done** | [`eval/BASELINE.md`](../eval/BASELINE.md): median `0.023s`, max `0.061s` (`n=20`). Synthetic `.txt` files, speed only. |
| **Fresh-clone test** | **done (Toby laptop) / pending (second machine)** | 2026-11-29: clone to working agent `177.53s` (`demo_steps=29.23s`), 5/5 demo queries MRR `1.00`, `21 passed 1 skipped`. Web + second machine pass pending tonight. |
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
