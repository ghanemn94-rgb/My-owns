# Library schema

The app runs on **SQLite**. The directive describes Supabase, which this project does not have. The same tables are ready for Postgres in `supabase/`, and nothing was sent to any Supabase account.

| Table | Holds | Key rules |
|---|---|---|
| `kb_source` | Publisher, title, link, licence, class A to E, how we read it | One row per link |
| `kb_kind`, `kb_rel` | The allowed kinds and the allowed relations between them | A new kind is a new row, not a schema change |
| `kb_item` | Every technique, mistake, cause, correction, drill, scenario, metric, study, video, plan, dataset, rule, shot name, movement, sign, playing option, choice rule, zone and phase. Arabic and English names, JSON body | `status`: draft, unreviewed, coach_reviewed, approved, rejected, deprecated. The two reviewed ones need a person's name. `locked` protects admin edits |
| `kb_item_source` | Which sources support an item | |
| `kb_link` | Typed relation between two items | The database refuses a relation between the wrong kinds |
| `kb_revision` | Each edit and review, with the old version | |
| `kb_import` | Each import and its counts | |
| `kb_fts` | Search index | SQLite only. Postgres uses a `tsvector` column |

One table with a `kind` was chosen over nineteen tables because the fields all pages share are the same, and links, review and history are written once. Postgres has a view for each kind.

## Files

| File | Use |
|---|---|
| `padel/db.py` migration 2 | Adds the tables. Changes no older table |
| `padel/db.py`, knowledge engine migration | Rebuilds the library tables to accept the new kinds and states. Old tables stay as `*_v1`, untouched |
| `supabase/migrations/20261230150000_padel_engine.sql` | The same for Postgres, plus empty player tables with owner rules |
| `supabase/migrations/20261229150000_padel_library.sql` | Postgres tables, row-level security, search |
| `supabase/seed.sql` | All content. Safe to run twice |
| `supabase/test.sql` | Checks. Passed on a local Postgres |
| `supabase/rollback/` | Removes only what the migration added |

No player data is in the Postgres files. The engine migration creates empty player tables, so a later move has a place to go. Moving is a separate decision (D-07). The owner chose on 2026-12-30 to stay on SQLite for now.

To undo in SQLite, restore the copy made by `padel backup`. The library tables hold no player data.

Diagram: [DATABASE_ERD.md](DATABASE_ERD.md).
