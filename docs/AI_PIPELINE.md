# AI pipeline and evaluation

## Steps for a clip

| # | Step | File | On failure |
|---|---|---|---|
| 1 | Check file, make a 1080p copy up to 60 fps | `padel/ingest.py`, `clip/run.py` | Clear message, retry |
| 2 | Check light, glare, steadiness, sharpness, frame rate | `clip/camera.py` | Advice, does not block |
| 3 | Player trims and taps themselves | `web/clip_pages.py` | – |
| 4 | Find people, follow the tapped one | `clip/follow.py` | Asks for a clearer tap |
| 5 | Joints for that person only | `clip/follow.py` | Joint marked hidden |
| 6 | Find the shot by hand speed and sound | `clip/moment.py` | Asks the player to mark it |
| 7 | Yes or no checks | `clip/measure.py` | "Unknown" with a reason |
| 8 | Claude looks at stills of up to 3 shots | `clip/ai.py` | Report from measurements only |
| 9 | Join with knowledge: cause, fix, drill, what if | `clip/advice.py` | – |
| 10 | Film | `clip/show.py` | – |
| 11 | DNA and plan | `padel/dna.py`, `padel/training.py` | Says evidence is thin |

## Rules that keep it honest

- Measurements decide first. AI may add a finding only from the list for that shot, and only with the shot where it is visible.
- AI text with any number is dropped.
- No score, no level, no exact ideal angle. The level is the player's own Playtomic number.
- One clip is an "early sign". A weakness needs two.
- Comparison is refused for different angles or shots.

## Changing the model

`PADEL_CLAUDE_MODEL` changes it. Cost limits are checked before each call. Another provider needs a class with the same `ask` and `say` as `padel/coach/claude.py`. None is needed today: Claude sees stills well enough to test the idea, and one provider means one privacy review.

## Evaluation

**What exists:** `padel evaluate` for full matches, simulated clips with known truth, 200+ tests.
**What is missing:** labels on real clips.

| Measure | How | First target (to confirm on the first 30 clips) |
|---|---|---|
| Right player followed | Watch the film | 95% |
| Shot moment | Marked by hand, within 0.1 s | 90% |
| Finding is correct | Two people who know padel, without seeing each other's answer | 90% of what the app says |
| Missed mistakes | Same labels | Report only |
| Says "unknown" when it should | Hidden or bad-angle clips | No finding on hidden joints |
| AI claim not supported by the picture | Read 10 reports | 0 |
| Coach answer uses only the player's data | 20 fixed questions, both languages | 20 of 20 |
| Time and cost per clip | `padel usage` | Under 2 minutes, under SAR 0.50 |

The owner chose not to use a qualified coach for reviewing the knowledge. The directive asks for independent coaches to validate advice. Without them, "finding is correct" rests on experienced players, and we say so in public claims.

**Test set:** at least 30 clips, 10 per shot, split by player so nobody is in both tuning and test. Mix indoor, outdoor, night, left-handed, 30 and 60 fps, glass reflections, and others in frame.

## Pilot

30 to 50 recreational players, 4 weeks, invitation only, written consent, no payment.

| Week | Activity |
|---|---|
| 1 | First clip, 10-minute call with 5 players |
| 2 | Plan and training log |
| 3 | Second clip of the same shot |
| 4 | Short survey, decision |

**Main measure:** share of players who upload another clip after their first plan.
Also: finished first analysis, time to first useful point, usefulness from 1 to 5, drills logged, return after 7 and 30 days, cost per active player. All except usefulness come from `match`, `training_log` and `usage_event`, so no tracking service is needed.
