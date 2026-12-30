# Knowledge engine

Rules decide, the library supplies the evidence, and AI only explains. The engine makes no AI call and costs nothing to run.
Counts by review state and measurements: [ENGINE_REPORT.md](ENGINE_REPORT.md). Tables: [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md), [DATABASE_ERD.md](DATABASE_ERD.md).

## What existed, and what was reused

| Asked for | Before | Now |
|---|---|---|
| Library of techniques, mistakes, causes, corrections, drills, scenarios, studies | Built and in the app | Kept, extended |
| Official rules | None | 93 rules, apart from coaching advice (`rules.txt`) |
| Shot names in three languages | Search aliases only | Names with separate axes for stroke, spin, direction, wall, intention and result (`terms.txt`) |
| Technique by phase | Clip analysis splits a shot in time | 14 phases, each with its text, signs, mistakes, causes, fixes and drills (`engine.profile`) |
| Movements | Inside techniques | 19 movements with trigger, steps, timing and cue |
| Court geometry and ball physics | `padel/court.py`, `padel/clip/physics.py`, `flight.py` | Reused. `geometry.py` turns metres into words the rules use, and refuses the impossible |
| Shot choice | Overheads on clips (`padel/clip/tactics.py`, `options.py`) | Kept. `decide.py` covers all shots from library rules and never offers what the clip says you could not reach |
| Root cause of a shot | `padel/clip/cause.py` | Kept. `engine.order` follows the same idea: place and feet before the stroke |
| Admin | Edit, link, review | Also states, conflicts, gaps, compare, restore, and a page to try a situation |
| Supabase | Library files only | Engine migration too. The app stays on SQLite by the owner's choice |

## How a decision is made

Input is a situation in fixed words (`STATE` in `padel/library/__init__.py`), for example where you are, the height of the ball and how much time you have. What is not known stays unknown.

| Step | Question | Where the answer comes from |
|---|---|---|
| 1 | Is it legal? | `rule` items: `when` and `forbids` |
| 2 | Can it happen from this place and ball? | `needs` of each `action` |
| 3 | Is there time? | `needs`, and the reach check from the clip |
| 4 | Can you do it with this balance? | `needs` |
| 5 | Does it fit the play? | `choice` rules and matching `scenario` items |
| 6 | How risky is it? | `risk` of the action |
| 7 | Can you get back? | `net` of the action |
| 8 | Is it right for this player? | Entered level, injury, repeated mistakes |

It returns a suggestion, alternatives, the reason and the knowledge id behind each, the technique and movement needed, what was refused and at which step, what is missing, and a confidence of supported, partial or insufficient. There are no success percentages, because none were measured.

- An option that depends on something unknown is listed as "depends on", never suggested.
- A shot that is possible but that no rule or source prefers is listed as possible, never suggested.
- When rules disagree, both reasons are shown.
- An injury removes risky shots that load it. Pain now removes every shot that loads it.
- If the partner's position is unknown, it says so.

## Adding knowledge without code

In `/admin/kb`, add an item, link it, then publish it. A new choice rule works on the next request. New items start as drafts, and drafts never reach players or the engine. An edit to a sourced item drops it to "AI-generated, unverified", because the source no longer says those exact words. "Coach-reviewed" and "Approved" need the name of a person. Every edit keeps the old version, which can be compared and restored.

## API

All need a signed-in user. A player id must belong to that user.

| Call | Gives |
|---|---|
| `GET /api/library/options` | The words a situation can use |
| `GET /api/library/search?q=&kind=` | Items, with state and support |
| `GET /api/library/item/{id}` | One item, its sources and links |
| `GET /api/library/technique/{id}` | The 14 phases |
| `GET /api/library/rules?group=` | Official rules with edition and link |
| `POST /api/library/decide` | A decision for `{situation, player}` |
| `POST /api/library/brief` | All the evidence for `{q, situation, player}`, without AI |

`engine.validate` checks claims: each needs a live knowledge id, and a claim about the player also needs an observation from their clip. It is ready for AI answers and tested, but no AI answer runs through it yet. Clip claims already have their own check in `padel/clip/claims.py`.

## Where it shows

Library pages for rules, names, movements, options and choice rules. A block on the clip report with good options for that situation. The coach chat. The admin pages.

## Cost

| Item | Cost |
|---|---|
| Decisions, search, evidence, admin | 0 per use. A few milliseconds of the same server |
| Storage | Under 20 MB |
| Coach chat | Same limit as before: the packet is still capped at 5,200 characters |
| Postgres later | Not needed now. Check the price on the day of the move |

## Run on real clips

2026-12-30, the four private club clips already used to build the clip analysis, so this is a check that it works, not a measure of accuracy. A tool picked the player to follow, not a person.

| Shots found | Situation could be read | Result |
|---|---|---|
| 7 | 4 | Bandeja each time, the same as the page's own suggestion. Both rest on the same library, so their agreement proves nothing about being right |
| | 3 | Said nothing: the court lines were not found (2) or the feet were not visible (1) |

In all 4 the depth of the lob, the side of the ball and the time available were unknown, and the page says so.

## Limits

- No coach reviewed any of it. The owner chose this.
- 92 of the 93 rules were checked against the full FIP text of 1 January 2026, read on 2026-12-30 from the copy on the Danish federation's site. One (a serve that touches the server's own wall) comes from an older edition, because the 2026 text does not name it. FIP's separate annexes on courts and rackets, and local competition rules, were not read.
- Where coaches disagree, both views stay and the item is marked `conflicting`.
- Thresholds that turn metres into words, such as "tight to the net", are ours.
- It has not been scored against labelled real shots, because there are none.
- User corrections in the admin page come from the admin's own account, because every query in the app is limited to its owner.
- Motion assets belong to the film work and are not part of this migration.
- The WhatsApp agent was not built. It needs an outside service and the owner's approval.
- Embeddings were measured before and not adopted. See [AI_INTEGRATION.md](AI_INTEGRATION.md).
