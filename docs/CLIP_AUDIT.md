# Short-clip analysis: audit and corrective work (2026-12-29)

Phase 1 of the owner's corrective directive. Accuracy evidence is in [accuracy.md](accuracy.md).

## Why the feedback was wrong

| What went wrong | Root cause | Fix |
|---|---|---|
| A bandeja was judged as a smash ("reach up") | One type was applied to the whole clip, and the smash height rule ran on it | `clip/kind.py` names each shot from several signs; each type has its own checks |
| Type came from one frame | Only the arm angle at contact was used | Ball or arm place, follow-through direction and jump are weighed; disagreement gives "probably" and only shared checks |
| A slow replay could count as another shot | Cuts and replays were unknown | `clip/scenes.py` finds cuts, freezes and replays |
| A shot was read as a bandeja 0.13 s early | Green chairs behind the player were taken for the ball, and repeated frames looked like a change of speed | `clip/ball.py` ignores ball-coloured things that stay put, and drops repeated frames |
| A shot of another player was counted in an edited clip | One frame with similar clothes colour was enough to pick a player in a new scene | The match must repeat in a tenth of the scene, else the scene is left out and the page says so |
| Praise on faulty shots | "No fault found" was worded as praise | One measured point at a time, never the whole shot |
| Notes did not explain | Knowledge had cause and fix, no effect | `effect` on all 44 mistakes; each note says what, when, what came before, cause, effect, fix, cue, drill, goal |

## State of each part

| Part | State |
|---|---|
| Smash and bandeja recognition | Working on 6 real overheads from one camera. Rules were tuned on them, so no accuracy claim |
| Vibora | Never named by the app. Offered as an alternative, because it needs the racket path. Its rules run when the player picks it |
| Volley or ground shot | Always "probably": the bounce is not seen |
| Other shots | Named in the taxonomy, not recognised. `kind.TREE` says what each one needs |
| Phases | Approximate, from body movement |
| Contact time | Ball path, else hand and sound, and the page says which |
| Ball | Only around contact, fixed camera only |
| Racket path, face, grip, spin, power, depth | Not measured. The app says so |
| Decision (was it the right shot?) | Phase 2, below. Overheads only, fixed camera behind the court. Otherwise not judged, and the page says why |
| AI review | Written, never run live (no key) |
| OpenAI and ElevenLabs voices | Written, off, never run (no key). The local voice is used |
| Outcome (X3, X4, winner) | Not detected, never claimed |
| Coach review | None. Every coaching item keeps the "not reviewed" label |

## Changes

- Pipeline: scenes, then the player in each scene, pose, swings, ball, type, checks, phases, advice, film.
- Database: no migration. Type evidence and phases live in the report file, and old reports still open.
- AI schema (`clip/ai.py`): gets the type evidence, may give a second opinion on type and an earlier cause. It never replaces the measured type.
- Film: red for the mistake, green for the correction, text in a strip under the picture, zoom on the joint, slow only around the shot, hand path, ball at contact, 1080p only from a 1080p source.
- Evaluation: `tools/clip_eval.py` scores labelled clips and keeps tuned clips apart from test clips. Cost: [CLIP_COST.md](CLIP_COST.md).

## Next

1. About 30 labelled shots the rules never saw, filmed at chest height at 60 fps.
2. One live AI review, after the owner adds a key.
3. Check the shot choice advice on new clips and from other cameras.

## Phase 2: "What should you have played?" (2026-12-30)

Three questions stay apart: what was the shot (`kind.py`), how well was it hit (`measure.py`), was it the right choice (`tactics.py`).

| Step | How | State |
|---|---|---|
| Court | `clip/place.py`: the court lines are searched under several lens curves. It is accepted only when at least 4 of them give the same court within 0.5 m | Found in 3 of 3 real clips, one camera. Not found in a short scene of an edited clip, so no advice there |
| Positions | Your ankles and the others' boxes, 0.3 to 0.65 s before contact, in metres | All four players in 6 of 6 real shots, checked by eye. No measured ground truth, so shown as estimates |
| Choice | Distance from the net and whether you were moving back pick a situation from the knowledge base. Near a zone limit the answer is "depends" | 6 real shots: 3 fit, 3 "depends". Nobody has confirmed these |
| Film | Freeze 0.45 s before contact. Blue is the ball we saw. Green, yellow and red are drawings and the picture says so | Run on 3 real shots |
| Page | Court from above with the real positions, options, what would change the answer, what we do not know | Arabic and English, phone and desktop |

Limits:

- Zone limits (4 m and 7.5 m from the net, 0.7 m margin) are our choice around the guide's wording, not from a study.
- Lob height and depth are not measured, and they matter most. Each answer says how they would change it.
- Opponents' places choose the side of the drawn target and are described in words. They do not change which shot is suggested.
- The end of the point and the quality of the hit are never used.
- A choose-first mode can show the options before the suggestion, because `tactics.decide` returns them separately. It is not built.
