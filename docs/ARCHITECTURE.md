# Architecture

Date: 2026-12-29. Branch `claude/project-thread-j4769b`.
In every diagram a solid line exists in code today. A dashed line is planned and has no code.

Costs are from [UNIT_ECONOMICS.md](UNIT_ECONOMICS.md). Tables and storage are in [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).

**The stack is Python, FastAPI, SQLite, Jinja and plain JavaScript.** There is no Supabase, React Native, Gemini or OpenAI in this repository. The directive asked not to recreate Supabase projects, and none was found to preserve. Moving to it is a decision (D-07 in [DECISIONS.md](DECISIONS.md)), not a given.

## 1. Overall system

```mermaid
flowchart LR
  P[Player phone browser] -->|video, taps, questions| W[FastAPI web app]
  W --> Q[(SQLite: users, jobs, history)]
  W --> F[(Disk: data/media)]
  Q --> K[Background worker]
  K --> CV[Pose, shot moment, measurements]
  CV --> F
  K --> KB[Coaching knowledge kb.json]
  K -->|cropped stills and measurements| C[Claude API]
  K --> V[Correction film: FFmpeg and Pillow]
  V --> F
  W -->|history brief and question| C
  W -.-> PAY[Payments]
  W -.-> WA[WhatsApp]
  F -.-> OS[(Private object storage)]
```

| | |
|---|---|
| Now | One process serves pages and runs one job at a time. Works on one machine. |
| Target | Same code split into web and worker processes, Postgres, private object storage. |
| Dependencies | FFmpeg, ONNX Runtime, rtmlib models (149 MB, downloaded once), Chromium for the talking coach and PDF. |
| Security boundary | Only the web app is reachable. Video leaves the server only as cropped stills, and only when an API key is set. |
| Cost | SAR 0 on your own machine without a key. Model for hosting in UNIT_ECONOMICS. |
| Missing | HTTPS hosting, object storage, payments. |
| Priority | P0 for hosting, the rest after the pilot. |
| Tests | `tests/test_web.py`, `tests/test_clips.py::test_whole_journey`. |

## 2. Existing and target

```mermaid
flowchart TB
  subgraph Existing
    A1[Web app, one process] --> A2[(SQLite)]
    A1 --> A3[(Local disk)]
    A1 --> A4[Worker thread]
  end
  subgraph Target
    B1[Web, 1 or more] --> B2[(Postgres with row security)]
    B1 --> B3[(Object storage, signed links)]
    B2 --> B4[Workers, 1 or more]
    B4 --> B3
    B5[Installed web app, then native if needed] --> B1
  end
  A2 -.->|copy, verify counts, switch| B2
  A3 -.->|copy, verify checksums| B3
```

| | |
|---|---|
| Why not now | One machine handles the pilot: at 180 core-seconds a clip, 4 cores at 25% use give about 14,000 clips a month. The bottleneck is having no real clip yet, not scale. |
| What makes it cheap later | All SQL is in `padel/db.py`; all files go through `MatchFiles` in `padel/storage.py`. Two files to replace. |
| Trigger to move | More than one server, or queue wait above 5 minutes at peak. |
| Data flow | Copy, compare row counts and checksums, switch, keep the old copy. Never convert in place. |
| Security | Row security in Postgres would back up the owner filter that is now only in code. |
| Cost | Supabase Pro about USD 25 a month plus use (third-party figure). |
| Missing | Region choice, which depends on the Saudi transfer rules. |
| Priority | P2. |
| Tests | The same suite must pass on both databases before switching. |

## 3. Mobile app

```mermaid
flowchart TB
  L[Sign up or log in] --> H[Home]
  H --> PR[Player profile]
  PR --> U[New clip: shot, side, consent]
  U --> G[Live camera check]
  G --> UP[Upload in chunks, resumes]
  UP --> T[Trim, tap yourself, optional contact moment]
  T --> R[Report: film, evidence, cause, what-if, drill]
  R --> D[Player DNA]
  D --> PL[2-week plan and log]
  R --> CO[Ask the coach]
  PL --> U
  R --> CMP[Side by side with an older clip]
  UP -.-> N[Native app, push notices]
```

| | |
|---|---|
| Now | Mobile web pages with a home-screen manifest. Arabic right-to-left and English. |
| Target | Pilot on the web. Go native only if the pilot shows filming or notices need it. |
| Components | `web/templates`, `web/static`, `web/clip_pages.py`, `web/i18n.py`. |
| API | See diagram 14. |
| Storage | Language and session cookies only. No video is kept in the browser. |
| Security | Content-Security-Policy, same-origin check on every change, HttpOnly session cookie. |
| Cost | SAR 0. Stores later: Apple about USD 99 a year, Google about USD 25 once (third-party figures). |
| Missing | Full-match pages in English. Push notices. |
| Priority | P1. |
| Tests | Chromium at iPhone size passed. **No real iPhone or Android phone tried.** |

## 4. Database

The entity diagram is in [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md#entity-diagram): 8 tables in SQLite, not Supabase.

| | |
|---|---|
| Target | Same tables in Postgres, with an owner policy on each. |
| Security | Every query filters on `owner_id`. Passwords and session tokens are stored as hashes. |
| Cost | SAR 0 now. |
| Missing | Postgres version, automatic backup. |
| Priority | Backup P0 before outside users, Postgres P2. |
| Tests | Isolation between two accounts, migration of an old database without loss, account deletion. |

## 5. Video upload and processing

```mermaid
sequenceDiagram
  actor P as Player
  participant W as Web
  participant D as Disk
  participant K as Worker
  P->>W: consent, shot, chunks up to 32 MB
  W->>D: append at the known offset
  P->>W: after a cut, asks for the offset and goes on
  W->>K: queue prepare
  K->>D: 1080p copy, up to 60 fps, original removed
  K-->>P: camera advice, trim and tap screen
  P->>W: trim, tap, optional contact moment
  W->>K: queue analyze
  K->>D: person.npz, clip.json, report.json, fix.mp4
  K-->>P: report
```

| | |
|---|---|
| Now | Works, including resume after a lost connection or a restart. |
| Target | Direct upload to object storage by short-lived signed links. |
| Limits | A clip is 2 to 60 s after trimming, 15 minutes before. 20 clips a day per account. |
| Security | File type is checked by FFprobe, names are fixed by us, path escapes are refused, media is served only to its owner. |
| Cost | About 60 core-seconds for a 5-second clip. |
| Missing | Automatic deletion after a chosen period. |
| Priority | Retention P0 before outside users. |
| Tests | Upload, resume, bad video, retry without re-upload. |

## 6. Computer vision

```mermaid
flowchart LR
  V[Clip] --> DET[YOLOX: every person]
  DET --> FO[Follow the tapped person both ways in time]
  FO --> PO[RTMPose: 17 joints]
  AU[Sound] --> MO
  PO --> MO[Shot moment: hand speed and sound]
  MO --> HI[Dense pose around the moment]
  HI --> ME[7 yes or no checks and plain measures]
  ME --> OUT[ok, issue, or unknown with a reason]
  V -.-> BALL[Ball tracking]
  V -.-> RKT[Racket tracking]
  ME -.-> D3[3D pose]
```

| | |
|---|---|
| Now | Joints in 2D. Checks are plain positions, such as hand above shoulder. No invented angle limits. |
| Target | A shot detector and ball tracker trained on our own consented clips. |
| Components | `padel/clip/follow.py`, `moment.py`, `measure.py`, `camera.py`. |
| Dependencies | rtmlib (Apache-2.0). A legal check of model weight licences is needed before selling. |
| When it abstains | Joint hidden, player too small, camera moving, wrong filming side, or too close to the line. |
| Security | Runs on our machine. Video is not sent anywhere in this step. |
| Cost | CPU only. |
| Missing | Ball, racket, contact point on the racket, 3D. The app says so and never reports them. |
| Priority | P1 test on real clips, P2 ball. |
| Tests | Simulated clips with known truth: 3 of 3 shots within 0.12 s. **Not measured on real padel.** |

## 7. AI coaching and retrieval

```mermaid
flowchart LR
  M[Measurements] --> A[Advice rules]
  KB[(kb.json: 39 mistakes, 18 drills, 12 scenarios)] --> A
  S[Stills of up to 3 shots] --> CR[Claude review, fixed answer shape]
  M --> CR
  KB -->|allowed ids for this shot only| CR
  CR --> CL[Cleaner: drops unknown ids and any number]
  CL --> A
  A --> R[Report]
  H[(Clips, DNA, plan, log)] --> B[Brief]
  KB --> B
  B --> CH[Claude coach]
  CH --> PA[Check numbers, turn ids into links]
  KB -.-> EMB[(Embeddings)]
```

| | |
|---|---|
| Now | Knowledge is picked by shot and mistake id. This is exact lookup, not embeddings. |
| Why no embeddings | The whole base is about 200 KB and every item has an id. Search by meaning adds cost and wrong matches. Reconsider above about 300 items. |
| Security | Player text and stills are marked as data, not instructions. Limits: USD 0.35 a clip, USD 130 a month for everyone. |
| Cost | About SAR 0.22 a clip and SAR 0.11 a question. **An estimate until the first live call.** |
| Missing | Live test with a key. |
| Priority | P0. |
| Tests | Fake client: made-up ids and numbers are removed, spending is recorded, no key still gives a report. |

## 8. Padel knowledge

```mermaid
flowchart LR
  T[5 techniques] --> M[39 mistakes]
  M --> I[7 measurable indicators]
  M --> C[Likely causes]
  M --> X[Correction and cue]
  M --> D[18 drills]
  M --> ALT[Other decision]
  SC[12 scenarios] --> O[Options with trade-offs]
  D --> ME[10 progress metrics]
  SRC[51 sources] --> M
  SRC --> D
  V[Reference videos: 23 places, all empty] -.-> T
```

| | |
|---|---|
| Now | Version 0.2.0, Arabic and English, sources on each item, `padel/knowledge/kb.json`. |
| Status | AI draft. No coach reviewed it, and the owner decided on 2026-12-29 not to use a human review. The app tells the player so. |
| Target | More evidence from coaches' teaching videos: we record facts in our own words with the link and time, and never copy video or text. |
| Items with open disagreement | Hidden from players. |
| Cost | SAR 0. |
| Missing | Other shots. Reference videos. |
| Priority | P1. |
| Tests | Every id used by code exists. Injury filter removes unsafe drills. |

## 9. Video generation and content library

```mermaid
flowchart LR
  R[Report] --> E{What helps?}
  E --> F[Correction film from the player's own clip]
  F --> F1[Slow motion, freeze, joints marked, text]
  E --> L[Link to a coach's own channel]
  E -.-> LIB[(Our filmed drills)]
  LIB -.-> F
  E -.-> G[Paid video generator adapter]
  G -.->|only with approval| LIB
```

| | |
|---|---|
| Now | The film is made on our machine from real pixels. Nothing in it is generated. |
| Target | Insert our own filmed drill when one exists. Plan in [CONTENT_LIBRARY.md](CONTENT_LIBRARY.md). |
| Components | `padel/clip/show.py`, the talking coach in `padel/talkvideo.py`. |
| Security | Films belong to one player and are deleted with the clip. |
| Cost | SAR 0 per film beyond CPU, about 7 s for a short clip. |
| Missing | Voice-over in the clip film. Filmed drills. Content admin page. |
| Priority | P1 voice-over, P1 filming, P2 admin page. |
| Tests | Film has the right length and size and opens. |

## 10. Agent orchestration

See [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md#orchestration). Role files are in `.claude/agents/`.

## 11. Hermes and WhatsApp

See [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md#whatsapp). Nothing is connected and no message can be sent.

## 12. Authentication and security

```mermaid
flowchart LR
  B[Browser] -->|HTTPS needed| G[Origin check, size limits]
  G --> S{Session cookie valid?}
  S -->|no| L[Login: scrypt, slow-down after wrong tries]
  S -->|yes| O[Owner id for this request]
  O --> Q[Every query filtered by owner]
  O --> M[Media only from the owner's folder]
  Q --> X[Export my data, delete my account]
  ENV[Environment variables] -->|API key| K[Worker only]
```

| | |
|---|---|
| Now | Email and password accounts with `padel serve --accounts`. Without it, one owner with an optional passcode. |
| Target | Password reset by email, then sign in with Apple or Google if we go native. |
| Storage | `user` holds a scrypt hash. `session` holds a SHA-256 of the token and ends after 60 days. |
| Boundary | The API key is read from the environment. It is never in the repo, a page, or a log. |
| Cost | SAR 0. |
| Missing | Reset email, encryption at rest, security review by a second person, audit log of admin actions. |
| Priority | Reset and disk encryption P0 before outside users. |
| Tests | Another account gets "not found" for every page and file. Wrong-password slow-down. Foreign-origin request refused. |

## 13. Infrastructure and deployment

```mermaid
flowchart LR
  DEV[Claude Code] --> GH[GitHub branch]
  GH -.-> CI[Tests on every push]
  CI -.-> ST[Staging]
  ST -.->|owner approves| PRD[Production: HTTPS proxy, web, worker]
  PRD -.-> BK[(Encrypted daily backup)]
  PRD -.-> MON[Uptime and spend alerts]
  GH --> LOCAL[Owner's computer: padel serve]
```

| | |
|---|---|
| Now | Runs on one computer. No hosting, no automatic tests on GitHub. |
| Target | One small server for the pilot. |
| Security | The repository is public. No video, player data or key may enter it; a test guards this. |
| Cost | About SAR 155 a month for 4 cores (third-party price of a German host). A Saudi region costs more and is not priced yet. |
| Missing | Host, domain, HTTPS, backup, alerts. Each needs approval because it costs money or publishes the app. |
| Priority | P0 for the pilot. |
| Tests | Restore a backup before the first outside user. |

## 14. API and data flow

```mermaid
flowchart LR
  B[Browser] --> A1["/login /signup /account"]
  B --> A2["/clip/new, /m/id/chunk, /c/id/..."]
  B --> A3["/players/id/dna, plan, log, coach"]
  B --> A4["/m/id: full match pages"]
  A2 --> CL[Claude Messages API]
  A3 --> CL
  A4 --> CL
  A4 -->|link pasted by the player| GD[Google Drive public file]
  S[First setup] --> HF[Model download]
```

| Route | Does | Who |
|---|---|---|
| `POST /signup`, `/login`, `/logout` | Account and session | Anyone, slowed after wrong tries |
| `GET /account/export`, `POST /account/delete` | Take or erase everything | Owner |
| `POST /clip/new`, `PUT /m/{id}/chunk` | New clip and its upload | Owner, daily limit |
| `POST /c/{id}/trim`, `/setup`, `/drop` | Trim, choose yourself, reject a false shot | Owner |
| `GET /c/{id}`, `/film`, `/c/{b}/vs/{a}` | Report, film, comparison | Owner |
| `GET /players/{id}/dna`, `/plan`, `POST /avail`, `/log` | Profile, plan, training log | Owner |
| `POST /players/{id}/coach` | Question to the coach | Owner, spending cap |

External calls: Claude (only with a key), Google Drive (only a link the player pastes), model downloads (first run). Cost, storage and security are as in diagrams 1, 5 and 12. Missing: a versioned JSON API, needed only for a native app (P2). Tests: `tests/test_web.py`.

## 15. Cost monitoring

```mermaid
flowchart LR
  J[Each job] --> U[(usage_event: tokens, USD, seconds, ok)]
  C[Each question] --> U
  U --> CAP{Month cap reached?}
  CAP -->|yes| OFF[Measurements only, no AI]
  CAP -->|no| ON[AI on]
  U --> CLI[padel usage --days 30]
  U -.-> AL[Alert to the owner]
  U -.-> DASH[Admin cost page]
```

| | |
|---|---|
| Now | Clips, full matches and history-coach questions are recorded. The cap stops spending before the call, not after. |
| Target | Weekly summary to the owner. |
| Security | Records hold no video and no text. |
| Cost | SAR 0. |
| Missing | Page and alert. |
| Priority | P1. |
| Tests | Budget tests: a call that could pass the cap is refused. |

## Pipeline: training data

```mermaid
flowchart LR
  A[Found] --> B[Licence and footage rights] --> C{Cleared?}
  C -->|no| Z[Listed, blocked]
  C -->|yes| D[Authorized download] --> E[Validate] --> F[One label format] --> G[Version] --> H[(Private storage)] --> I[Train and test, split by player] --> J{Better than now?}
  J -->|yes| K[Production]
```

State: 21 sources reviewed, **none cleared**, nothing downloaded. The registry tool refuses imports until the rights and a named approval are recorded. The registry lives in the project's shared files (`datasets/`). Best path: our own clips with written training consent. A player's normal use never counts as that consent.

## Pipeline: coaching knowledge

```mermaid
flowchart LR
  A[Source] --> B[Evidence level] --> C[Our own wording] --> D[Review status] --> E[Arabic] --> F[kb.json] --> G[Test every id] --> H[Coach]
  F -.-> I[Embeddings]
```

State: works for three shots. Review status is "not_reviewed" on all items. Embeddings are not needed at this size.

## Pipeline: training videos

```mermaid
flowchart LR
  A[Filmed or licensed] -.-> B[Technical check] -.-> C[Technique check] -.-> D[Compress] -.-> E[(Storage)] -.-> F[Tag] -.-> G[Map to mistake and drill] -.-> H[Report shows it]
```

State: 23 places are ready in the knowledge base and all are empty. See [CONTENT_LIBRARY.md](CONTENT_LIBRARY.md).
