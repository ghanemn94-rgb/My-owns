# Database and storage

SQLite in WAL mode at `data/padel.db`. Code: `padel/db.py`. Schema version is in `PRAGMA user_version` (now 2).
Migrations only add. An older database opens and upgrades itself without losing rows (tested).

The coaching library has its own tables: see [data/DATABASE_SCHEMA.md](data/DATABASE_SCHEMA.md).

## Entity diagram

```mermaid
erDiagram
  USER ||--o{ SESSION : has
  USER ||--o{ PLAYER : "owner_id"
  PLAYER ||--o{ MATCH : "clips and matches"
  MATCH ||--o{ CORRECTION : fixes
  PLAYER ||--o{ TRAINING_LOG : did
  PLAYER ||--o{ CHAT : asked
  USER ||--o{ USAGE_EVENT : "owner_id"
  USER { text id PK
    text email UK
    text pass_hash
    text lang
    int train_ok
    real train_at }
  SESSION { text token_hash PK
    text user_id FK
    real expires_at }
  PLAYER { text id PK
    text owner_id
    json profile }
  MATCH { text id PK
    text owner_id
    text player_id FK
    text status
    text stage
    real progress
    json context
    json setup
    json summary }
  CORRECTION { text id PK
    text match_id FK
    text event_id
    text field
    text old
    text new }
  TRAINING_LOG { text id PK
    text player_id FK
    text drill
    text feel }
  CHAT { text id PK
    text player_id FK
    text role
    text content }
  USAGE_EVENT { text id PK
    text owner_id
    text kind
    text model
    int tokens_in
    int tokens_out
    real usd
    real seconds
    int ok }
```

`owner_id` is a user id, or `local` in the personal version. It is not a foreign key, because the personal version has no user row.

## Data dictionary

| Table | Field | Meaning |
|---|---|---|
| player | profile | Name, side, hand, Playtomic level, goal, injuries, days, minutes, people, court. Health answers are optional. |
| match | context.kind | `clip` or absent (full match). |
| match | context | For a clip: shot, where the net is, consent. For a match: score, partner and so on. |
| match | status | `uploading`, `queued`, `running`, `setup`, `done`, `failed`. |
| match | setup | Taps on the player, chosen contact moment, rejected shots, court lines. |
| match | summary | Small result used by lists, DNA and comparison. The full report is a file. |
| correction | field, old, new | What the player fixed. Useful for measuring accuracy. |
| training_log | feel | How the drill felt. Moves the plan forward or back. |
| usage_event | kind, ref | What was spent and on which clip. No content. |
| user | train_ok | Separate permission to train models. Off by default. |

## Storage

```
data/media/<owner>/<clip>/
  video.mp4      working copy; the original is removed after it is made
  view.json      camera check
  person.npz     joints of the chosen player only
  clip.json      measurements
  report.json    report
  fix-ar.mp4     correction film, poster.jpg
```

Everything for one clip is in one folder, so deleting it removes all of it. Files are served by the app after an owner check. There are no public links.

**Missing:** automatic deletion after a period, daily backup, encryption at rest, object storage with signed links.
