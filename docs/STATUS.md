# Sift Evidence & Readiness Audit (`docs/STATUS.md`)

**Last Updated:** 2026-11-27  
**Target Demo Date:** Friday, 4 December 2026  

Honest tracking of required evidence items. Items without complete verified proof remain explicitly marked **`not done`** until closed.

| Item | Status (`done` / `not done`) | Observed State & Proof (File or Link) |
|---|---|---|
| **CI green on `main`** | **done** | PR [#7](https://github.com/olatunjitobiloba/Sift/pull/7) approved by `@SergiusE` and merged into `main` (`e437d26`); `main` push CI **[Run #46183585406](https://github.com/olatunjitobiloba/Sift/actions/runs/46183585406)** passed green in **21s**. Ruleset `Protect main` (`#27233570`) enforces 1 PR approval + required `test` CI check (`bypass_actors: []`), and PR #16 proved broken tests turn CI red. |
| **`/api` backend relay** | **scaffold only, Docker untested** | On branch `feature/api-scaffold` (commit `199b41a` fixed `package.json` ES module + `tsc` build, no PR open yet). Port `3000` `/health` verified locally; `api/docker-compose.yml` + `api/.env.example` remain deferred/empty. Decision: keep `/api` as scaffold only; demo working agent flow. |
| **Eval: keyword vs meaning scores** | **done** | Recorded on 15 lecture notes / 15 human-memory queries in [`eval/SPIKE.md`](../eval/SPIKE.md) & [`eval/BASELINE.md`](../eval/BASELINE.md): Keyword strict AND MRR `0.00`, Keyword lenient OR MRR `0.89`, Embedding & Hybrid RRF (`k=60`) MRR `0.97`. |
| **2+ real student interviews** | **not done** | Verbatim log template ready in [`docs/interviews.md`](./interviews.md); ask 2 classmates *"How do you find old lecture notes today?"* this weekend and paste word-for-word quotes before Sunday night. |
| **Dr Comfort's approval in writing** | **not done** | Verbal/relayed approval (`React, Expo, Express`) is recorded as ADR 002 in [`docs/DECISIONS.md`](./DECISIONS.md); written screenshot confirming Python local agent & weekly Java Swing labs is still pending. |
| **1,000-file search timing (`NFR1`)** | **done** | Measured live via [`eval/time_search.py`](../eval/time_search.py) on 2026-11-27 (1,000 synthetic `.txt` files, scan `10.24s`, `n=20` HTTP queries): **median `0.0230s`, max `0.0606s`** (Windows 11, i7-13620H). Logged in [`eval/BASELINE.md`](../eval/BASELINE.md) (speed only, not relevance quality). |
| **Fresh-clone test passed** | **done (local) / not done (2nd machine)** | Passed clean `.venv` fresh-clone test & timed 5-minute demo rehearsal on Toby's laptop (`main` / Day 17 branch); still pending a teammate running the `README.md` Quick Start on a second machine. |

---

## Team Module Ownership Status (Add Your Evidence)

| Owner | Module / Evidence Task | Status | Target File |
|---|---|---|---|
| **Somto** | Confirm `main` CI green, branch protection screenshot, `docs/REQUIREMENTS.md` check | `not done` | [`docs/evidence/`](./evidence/README.md) |
| **Sharon** | UI accessibility & error states checklist + 5 viva lines | `not done` | `docs/UI-CHECK.md`, `docs/viva/sharon.md` |
| **Philip** | Mobile pairing demo recording + 5 viva lines | `not done` | `docs/viva/philip.md` |
| **Elisha** | `/api` scaffold (port `3000` `/health` ok, `tsc` fails `TS1295`, Docker empty/untested, PR pending) + `docs/TRANSCRIPTION.md` + 5 viva lines | `scaffold only` | `api/`, `docs/TRANSCRIPTION.md`, `docs/viva/elisha.md` |
| **Tobi** | Local agent, `NFR1` 1,000-file timing, ADR 001/002, CI, 5 viva lines | `done` *(pending PR #7 merge + Java email)* | [`docs/viva/tobi.md`](./viva/tobi.md), [`eval/BASELINE.md`](../eval/BASELINE.md) |
