# Decisions

| # | Date | Decision | By | Why |
|---|---|---|---|---|
| D-01 | 2026-12-29 | Keep Python, FastAPI and SQLite | Working default | It works; no need to rebuild |
| D-02 | 2026-12-29 | No quizzes or Padel IQ | Owner | Directive |
| D-03 | 2026-12-29 | Measurements lead, AI adds | Working default | Checkable, cheap, works without a key |
| D-04 | 2026-12-29 | No human coach review; learn from coaches' teaching videos | Owner | We record facts in our words with a link, and copy nothing |
| D-05 | 2026-12-29 | Show only the official Playtomic level, no estimate of ours | Owner | See below |
| D-06 | 2026-12-29 | No score for the player | Directive | No arbitrary ratings |
| D-07 | open | Move to Supabase? | Owner | Recommend after the pilot |
| D-08 | open | Make the repository private? | Owner | Recommend yes |
| D-09 | open | Where to host? | Owner and lawyer | Depends on transfer rules |
| D-10 | open | Record our own training data? | Owner | Drafts are ready |
| D-11 | 2026-12-29 | One `kb_item` table with a kind, not eleven tables | Database thread | See [data/DATABASE_SCHEMA.md](data/DATABASE_SCHEMA.md) |
| D-12 | 2026-12-29 | Full-text search, no embeddings yet | Database thread | Two more hits in 20 did not justify 135 MB. See [data/AI_INTEGRATION.md](data/AI_INTEGRATION.md) |
| D-13 | 2026-12-29 | Report real counts below the targets | Directive | No reworded copies to reach a number |

## D-05 in detail

- The player copies the number from their Playtomic profile. The app labels it as entered by the player, not verified.
- Search results for Playtomic's [third-party documentation](https://third-party.playtomic.io/endpoints/players/) show a player level field for **clubs**. Access is reported as limited to clubs on certain plans. Their help page says player data is still being worked on, so availability is unclear. No route for a player or an outside app was found. The site is blocked from here, so this was not read at the source.
- Band names come from Playtomic's [levels page](https://helpmanager.playtomic.com/hc/en-gb/articles/20563641264145-The-Playtomic-Levels-Algorithm), also through search. Arabic names are our translation. That page stops at 5.6. 6 to 7 as professional comes from their coaches' presentation. Between 5.6 and 6 we show no name.
- To show "verified by Playtomic" we would need a partner club.
- Old reports that hold a video estimate no longer show it.

## Skill chart (2026-12-31)

- Ghanem asked for a radar with percentages: bandeja on top, defence right, smash at the bottom, attack left. We added preparation, balance, contact and volley between them.
- Technique axes: checks that looked right out of checks that could be measured. Attack and defence: how often the shot choice suited the situation, from the front or middle and from the back. Shots on the line between two options are not counted.
- It is not a level and is never compared with other players. The page says so.
- No number under 5 shots or from a single check, "early number" under 15 shots, latest 30 shots only. These limits are our own choice, not from a study.
- The old "no scores" line on the profile page is gone. Nothing new is stored in its own table: the rows sit in the clip summary, and older clips are read from their `clip.json`.
