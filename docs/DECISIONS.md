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

## Stroke quality and court play (2026-12-31, split 2027-01-01)

- Ghanem asked for a percentage chart, then said strokes and play are two different things and must not share one chart. The profile page now has two blocks.
- **Stroke quality:** a radar of strokes only. Ghanem wants every padel stroke on it (2027-01-01): bandeja, smash, volley, forehand, backhand, serve, lob, glass, vibora. A percentage is the checks that looked right out of those that could be measured. Preparation, contact and balance are detail under each stroke, never axes.
- Forehand, backhand and serve use a first set of body-only checks (`padel/clip/basic.py`), taken from the library lessons. Their limits are our own choice. They feed the chart only, not the clip report. A groundstroke counts only when the player was behind the service line or confirmed the type, because the bounce is not seen.
- Two checks were dropped after real clips (2027-01-01). Serve contact height: the contact time can be a quarter of a second off and the hidden hand is drawn wrongly, so it reported a fault that was not there. Racket side: with a late contact time the end of a forehand looks like a backhand, so such a shot is left out instead. Stepping in after a serve counts only when the player confirmed the serve, because the app recognises a serve by that same step.
- Lob and glass have no number: the app cannot recognise them until it follows the bounce and the walls. Vibora counts once the player corrects a shot to it. The page says so for each.
- Clips analysed before this need a new analysis before their serves and groundstrokes count.
- **Play on court:** a heat map, then attack (front and middle) and defence (beyond 7.5 m from the net). Each has two numbers: how often the shot choice suited the situation, and technique in those shots. Shots on the line between two options are not counted as choices.
- The map shows where the player stands in the last 5 matches. With no match it shows where clip shots were hit from, and the page says which one it is.
- It is not a level and is never compared with other players. The page says so.
- No number under 5 shots, "early number" under 15, latest 30 shots only. A whole stroke also needs two different checks. These limits are our own choice, not from a study.
- No new table: rows sit in the clip summary, and older clips are read from their `clip.json`.

**2027-01-01, long match uploads.** The browser sends the file's index and only the bytes of the chosen minutes (`padel/mp4part.py`); the server writes them in place in a sparse file and ffmpeg cuts from it. Nothing is re-encoded on the phone, so quality is unchanged. Shrinking on the phone would need in-browser video encoding, which could not be tested on an iPhone here. Uploading in the background needs a native app.

## Upload over an unreliable path (2027-01-01)

Pieces of 1 MB, four at a time, any order; 20 s of silence ends a piece and it is sent again. The page names the real reason (no reach, offline, server error) and only after 12 s without progress. Checked with forced drops (`tools/slow_net.py`): 2.2 GB in Chromium and 5.84 GB in macOS WebKit (`tools/webkit_upload.swift`), synthetic files, received identical. Not proven on an iPhone. Videos of 500 MB or more that land in `PADEL_INBOX` are offered on the upload page (single-owner mode only).

## Court lines by our own model (2027-01-02)

- Ghanem's rule: only code and weights that may be sold, no AGPL, no non-commercial, no unlicensed. We found no court model that fits, so we trained a small one from scratch (2.4 M weights, 10 MB) on courts drawn by code (`tools/court_draw.py`, `tools/court_train.py`). No footage of anyone was used for training.
- CourtSense (`courtsense/calibrate`, MIT) was read as a reference for the idea of fitting a court model. None of its code or weights is used.
- The model only says which pixel belongs to which line. A real camera and lens are then fitted to a 10 x 20 m court, and each line is measured on the picture itself. Confidence comes from that measurement, not from the model.
- Nets: the tape may be white or dark, and up to 12 cm off the official height. A court that only fits with a higher net is refused.
- After the first blind match failed: the bottom of the net is a tenth map. Its height off the floor (0 to 8 cm) is solved, not assumed. Low support on the side lines, or a net foot away from where the model saw it, lowers confidence. The far wall has to be reached by our own floor colour; a walkway in another colour means it is the next court's wall. A sure answer is repeated on a slightly smaller picture and has to agree.
- Under 0.55 confidence the player is asked to correct the points. Every correction is kept in `court_fix` with the old guess, for later training with separate consent.
- Off by default (`PADEL_COURT_AI=1`).
- Positions behind the walls mean the side was not measured. Those numbers are left out with a reason instead of being shown as approximate.

## Five layout fixes after the design review (2027-01-02)

- Ghanem approved these five as an exception to "keep the current design". Colours, type, photos and logo did not change.
- Bottom bar (`web/templates/tabs.html`): home, profile, plan, coach. Hidden before the first player and on sign-in, upload and marking pages, where one step has to be finished (`NO_TABS` in `web/app.py`). With several players and no player in the page, it follows the player of the newest video.
- Shot report: the first fault is open, the others are rows. What we could not judge is the first row under "More detail", so the limits stay easy to find.
- Plan: sessions first, settings at the bottom. The line under the title says which settings the plan used.
- Marking page: the text above the start button says what is missing.
