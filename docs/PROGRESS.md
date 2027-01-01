# Progress

Test evidence is in `tests/`. Actual cost covers paid services only; it was SAR 0 for every row.

| Release | Feature | Deliverable | Done by | Depends on | Status | Accepted when | Evidence | Blocker | Cost est. | Done |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Upload | Resume, trim, tap | Main | – | Verified on synthetic | 5 phones | test_clips | Real phones | 0 | 2026-12-29 |
| 1 | Part of a match | The phone sends only the chosen minutes of a long video | Main | – | Verified on synthetic videos up to 4.4 GB in desktop Chromium; not yet on an iPhone | 5 phones | test_part | Real phones | 0 | |
| 1 | Camera advice | 7 checks, live check | Main | – | Implemented | 9 of 10 agree | test_clips | Real clips | 0 | |
| 1 | Technique | Own checks per type, type from several signs, phases, replays not counted | Main | – | Ran on 6 real overheads, faults caught in 5; tuned on the same clips | AI_PIPELINE targets | test_clips | New real clips | 0 | |
| 1 | Cause and What If | AI review, 12 scenarios | Main | Key | Implemented | 10 clean reports | fake client | API key | SAR 3 | |
| 1 | Correction film | Slow motion, marks, text, local AI voice | Main | – | Redesigned (red, green, text under the picture); ran on 3 real clips with voice; nobody has judged the voice yet | Owner likes the voice | test_clips | – | 0 | |
| 2 | Shot choice | Court, four positions, suggested shot and options, in film and page | Main | – | Ran on 6 real overheads from one camera; no ground truth | New clips agree | test_tactics | New real clips | 0 | |
| 3 | Read the play first | Ball flight, footwork, reachable options, cause, history | Main | – | Ball followed from the opponent on 10 of 16 real non-serve shots with a known court place (was 4), lobs and one bounce included; says so on the rest. Tuning clips, not accuracy. No coach has confirmed it | New clips agree | test_read | New clips with the ball in view | 0 | |
| 3 | 3D coach film | Coach starts at the player's place and steps to the ball | Main | – | Prototype for one shot, not in the app | Any shot, in the app | check script | Reference motion | 0 | |
| 1 | English everywhere | Match pages, report, PDF, drills, guide | Main | Key | Fixed text verified; AI text in English not run live | No Arabic in English mode | test_english, test_web | API key | 0 | |
| 1 | Learning from corrections | Confirm or correct a shot type; a new version is used only if it wins on held-out clips and no type gets worse; undo | Main | Consent | Verified on made-up numbers only (`padel/learn.py`) | 30 confirmed shots from 10 clips | test_learn | Real corrections | 0 | |
| 1 | Lessons in the report | A short lesson per shot type found, and hand timing beside the coaches' for bandeja and vibora | Main | – | Verified on synthetic | Owner reads it | test_engine | – | 0 | |
| 1 | Claude key on the Mac | Kept in Keychain, tried with one small call | Main | Key | Tested with a fake Keychain; not run on a Mac | Real answer on the Mac | test_key | API key | – | |
| 1 | Player DNA | Evidence-linked profile | Main | – | Verified | Proof on each line | test_clips | – | 0 | 2026-12-29 |
| 1 | Plan | 2 weeks, adapts to log | Main | – | Verified | Changes with evidence | test_clips | – | 0 | 2026-12-29 |
| 1 | Coach | History chat, 2 languages | Main | Key | Implemented | 20 of 20 | fake client | API key | SAR 2 | |
| 1 | Progress loop | Comparison film | Main | – | Verified on synthetic | Real pair | test_clips | Real clips | 0 | |
| 1 | Accounts | Sign up, export, delete, auto-delete, reset | Main | – | Verified | Real mail service | test_clips, test_care | Email service | 0 | |
| 1 | Playtomic level | Official number only | Main | – | Verified | No estimate anywhere | test_coach, test_web | – | 0 | 2026-12-29 |
| 1 | Knowledge | 4 shots, version 0.3.0 | Knowledge thread | – | Draft, not reviewed | Sources on each item | build.py | – | 0 | 2026-12-29 |
| 1 | Coaching library | 7 connected databases, search, admin | Database thread | – | Verified, not reviewed by a coach | Counts in docs/data | test_library | – | 0 | 2026-12-29 |
| 1 | Data rights | 21 sources | Dataset thread | – | None cleared | – | registry tool | Legal | 0 | 2026-12-29 |
| 1 | Hosting | – | – | Approval | Not started | HTTPS for invited users | – | Approval | SAR 155+ a month | |
| 2, 3 | Backlog | See roadmap | – | Pilot | Not started | – | – | – | – | |
