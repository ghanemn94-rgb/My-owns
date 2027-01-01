# Current state

Audit date: 2026-12-29. Start commit `1968faa`, work on branch `claude/project-thread-j4769b`.

## What was here before this work

A working app for **full matches** in Arabic: upload, court lines, four-player tracking, shots and points, a report with clips and a 4-week plan, a talking coach, PDF, a match chat, and Apple Watch data. One owner, no accounts. 176 tests passed before any change.

It had no short-clip analysis, player history, adaptive plan, English, accounts, or cost record. Those were the MVP 1 gaps.

## What the audit asked for

| Question | Finding |
|---|---|
| Framework | Python 3.12+, FastAPI, Jinja pages, plain JavaScript |
| Database | SQLite, 8 tables. **No Supabase in the repository** |
| Storage | Local disk, private to the owner |
| Vision | YOLOX and RTMPose through rtmlib, OpenCV, FFmpeg. No ball tracking at the audit; since then the ball is followed around contact in short clips (fixed camera only) |
| AI provider | Claude only. No Gemini or OpenAI |
| Video | Real FFmpeg and Pillow rendering of the player's own clip |
| Voice | Supertonic for the drawn coach, VoxCPM2 for the realistic one. Both run locally |
| Hosting and CI | None |
| Secrets | None found in the repository. A test guards media and data files |
| Hardcoded results | None in reports. The only sample is the marked demo match |

## What works now, and how we know

| Area | State | Evidence |
|---|---|---|
| Accounts, isolation, export, delete | Working and verified | Tests with two accounts |
| Clip upload, resume, trim, choose yourself | Working and verified | Tests and a phone-sized browser run |
| Camera advice | Implemented, real phones untested | Synthetic clips |
| Measurements for smash, volley, bandeja | Implemented, accuracy on real padel unknown | Synthetic clips with known truth; pose models run on AI-generated badminton clips |
| Shot type worked out from several signs, with alternatives (audit: [CLIP_AUDIT.md](CLIP_AUDIT.md)) | Implemented. 6 of 6 real overheads agree with Claude's own viewing, but the rules were tuned on the same clips | [accuracy.md](accuracy.md) |
| Correct movement drawn beside the player's shot | Working. An illustration from the guide, not footage | `tests/test_model.py`, looked at by eye |
| Was it the right shot? Court and positions from the clip, options from the guide ([CLIP_AUDIT.md](CLIP_AUDIT.md)) | Implemented for overheads, fixed camera. Ran on 6 real shots from one camera, not confirmed by anyone | `tests/test_tactics.py`, looked at by eye |
| What happened before the shot: opponent's contact, movement, reachable options, cause ([CLIP_AUDIT.md](CLIP_AUDIT.md)) | Implemented, narrow. It could read 1 of 6 real shots and says why on the others | `tests/test_read.py`, one shot checked frame by frame |
| Feasibility gate, split step, evidence for every claim ([CLIP_AUDIT.md](CLIP_AUDIT.md), Phase 4) | Implemented, narrow. Same one readable real shot | Synthetic cases in `tests/test_read.py`, one real shot |
| Blind test tool ([BLIND_TEST.md](BLIND_TEST.md)) | Tool runs. **No result**: no unseen clips, no coach labels | One known clip, to check the tool only |
| Coach voices, choice page, film sound ([COACH_V5.md](COACH_V5.md)) | Working and tested with free local voices. Paid providers written, **never run** | `tests/test_voices.py`. Dialect not judged by the owner yet |
| Coach movements and 3D coach ([COACH_V5.md](COACH_V5.md)) | 5 movements described, 4 drawn by code. The 3D film is a prototype outside the app | `tests/test_motion.py`, looked at by eye. No coach checked it |
| Correction film, side-by-side comparison | Working and verified on those clips | Tests, looked at by eye |
| Player DNA, plan, training log | Working and verified | Tests |
| Stroke quality radar (all 9 strokes), and court heat map with attack and defence (`padel/kpi.py`, top of the profile page) | Percentages shown on **synthetic** shots and matches only. Under 5 shots shows no number. Lob and glass are not recognised, vibora only after a correction. Shot choice covers bandeja and smash only | `tests/test_kpi.py`, looked at by eye |
| First body checks for serve, forehand and backhand (`padel/clip/basic.py`) | On **real** tuning clips: 4 serves read, no fault reported on them. 2 forehands named but not counted (player not behind the service line). No real backhand read yet | `tests/test_kpi.py`, frames looked at by eye, no coach |
| AI clip review and history coach | Implemented, **never run live** | Fake client only; no API key here |
| Official Playtomic level | Working and verified as player-entered | Tests. The app no longer estimates any level |
| Coaching library, search, sessions, admin page | Working and verified | `tests/test_library.py`. Counts in [data/ENGINE_REPORT.md](data/ENGINE_REPORT.md), none reviewed by a coach. See [data/](data/README.md) |
| Knowledge engine: official rules, shot choice, 14 technique phases, API, block on the clip report | Working on **synthetic** situations | `tests/test_engine.py`, [data/KNOWLEDGE_ENGINE.md](data/KNOWLEDGE_ENGINE.md). Never scored against labelled real shots |
| Library inside the coach chat | Implemented, **never run live** | Fake client only |
| Supabase files for the library | Ran on a local Postgres only | `supabase/test.sql` |
| Full match pipeline | As before | See [accuracy.md](accuracy.md). No real phone match yet |

## The single biggest unknown

One real padel rally (TV camera, 2026-12-29) has been run for tracking and shot timing. It has no smash. Six real overheads from one high club camera were also run privately: faults caught in five, see `accuracy.md`. No phone clip has gone through this app. Until one does, nobody can say how accurate the advice is.

## How to run

```bash
pip install -e . && padel serve --accounts
```
