# Library schema

The app runs on **SQLite**. The directive describes Supabase, which this project does not have. The same tables are ready for Postgres in `supabase/`, and nothing was sent to any Supabase account.

| Table | Holds | Key rules |
|---|---|---|
| `kb_source` | Publisher, title, link, licence, class A to E, how we read it | One row per link |
| `kb_item` | Every technique, mistake, cause, correction, drill, scenario, metric, study, video, plan and dataset. Arabic and English names, JSON body | `status`: draft, unreviewed, approved, rejected. Approval needs a reviewer name. `locked` protects admin edits |
| `kb_item_source` | Which sources support an item | |
| `kb_link` | Typed relation between two items | The database refuses a relation between the wrong kinds |
| `kb_revision` | Each edit and review, with the old version | |
| `kb_import` | Each import and its counts | |
| `kb_fts` | Search index | SQLite only. Postgres uses a `tsvector` column |

One table with a `kind` was chosen over eleven tables because the fields all pages share are the same, and links, review and history are written once. Postgres has a view for each kind.

## Files

| File | Use |
|---|---|
| `padel/db.py` migration 2 | Adds the tables. Changes no older table |
| `supabase/migrations/20261229150000_padel_library.sql` | Postgres tables, row-level security, search |
| `supabase/seed.sql` | All content. Safe to run twice |
| `supabase/test.sql` | Checks. Passed on a local Postgres |
| `supabase/rollback/` | Removes only what the migration added |

Players' data is not in the Postgres files. Moving it is a separate decision (D-07).

To undo in SQLite: `DROP TABLE` the seven `kb_` tables and set `PRAGMA user_version=1`. No player data is in them.

Diagram: [DATABASE_ERD.md](DATABASE_ERD.md).
