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

## Phase 3: read the play before the technique (2026-12-30)

**Why the earlier film blamed the shoulders.** `advice.py` could only choose among body checks taken around contact. It ranked them by how often they appeared and by a hand-set impact weight. Nothing measured the ball's flight, the opponent's contact, the player's steps, or what was reachable. The shoulders were the best answer to the wrong question. The drawn coach also stood at the ball from the start, so it hid the movement problem.

| Step | How | State |
|---|---|---|
| Camera | `flight.Cam`: full camera from the court lines, one focal length, lens curve from `place.py` | Lines fit on the one clip used |
| Incoming ball | `flight.incoming`: one path with gravity and air drag must pass through at least 10 seen points, start at an opponent and end near the player. Gives the opponent's contact time, height and landing point. Spin is ignored | 1 of 6 real shots. In 5 the ball left the picture or no single path fitted, so the page says it could not read the play |
| Movement | `steps.moves`: feet on the court in metres. Did the player stop at the opponent's contact, when did the racket hand go up, new steps, one long reach, lean at contact | Same shot, checked frame by frame |
| Options | `options.options`: for each shot, where to stand, how far, how fast, over the whole path. Nothing unreachable is suggested | Same shot |
| Cause | `cause.find`: symptom, cause, evidence time, what else it could be, early or faster, would a shoulder turn alone have fixed it. No evidence gives "none" | Same shot |
| Report | Section "What happened in the play?" comes before technique. Body notes from the same shot are marked "likely a result" and move down | Arabic and English, phone width |
| History | Migration 4 adds `movement_history` and `decision_history`. A repeated cause is counted across clips | `tests/test_read.py` |
| AI rules | Situation, movement and choice first. Never "run faster" unless speed was the problem. The file name is not evidence | Never run live (no key) |

### The test shot (g2y, 21.56 s), from the unedited clip

| Question | Answer | Evidence |
|---|---|---|
| What was attempted? | An overhead, improvised and leaning | Racket above the head at contact; the intention is unknown |
| Was it a good choice? | Not from there | The ball was just above head height and on the left of a right-hander |
| Backhand volley? | Yes, the most comfortable option | A place for it was about half a metre away or less |
| Controlled overhead, bandeja, gancho? | Only by hurrying | About 1.6 m to cover in the time left. A gancho is not modelled separately |
| Let it bounce? | Possible, safer, gives up the net | Lands about 3 m from the back glass |
| Move earlier or faster? | Earlier. Speed was not the limit | About 0.9 s from the opponent's contact |
| Stop advancing earlier? | Yes | Still moving at about 2.3 m/s when the opponent hit, no visible stop |
| Main issue | Footwork and timing first, then choice | Racket up after more than half the time, then one long reach |
| Would a shoulder turn alone have fixed it? | No | The ball's place next to the body forced the lean |

This is one shot, one camera, and no coach has confirmed it. Distances are estimates from one camera.

Limits:

- Limits such as "still" (0.8 m/s), "calm" (1.5 m/s) and the shot zones are our choices, not from a study.
- A high lob that leaves the top of the picture is not joined across the gap. A trial that joined pieces gave wrong paths, so it was removed.
- The 3D coach film is a prototype for this one shot. Its movement is keyed by hand and checked by a script (racket meets ball, feet do not slide, floor, speed, racket and body). It is not in the app, where the film is still the earlier style.
- `validated_reference_motions`, `coach_review_results` and a table for animation checks are not built: there is no reference motion or coach review to store.

## الفيديو الممنتج

- شخص بملابس مختلفة تمامًا أخذ مكانك (مثل المدرب المرسوم) ما ينحسب ضربة لك.
- الإعادة تنعرف بعد قطع أو تجميد. وإذا المشاهد تذوب في بعض، تنعرف بس لما يكون فيه دليل ثاني إن الفيديو ممنتج (شخص ثاني أخذ مكانك) والضربة في نفس النقطة.
- **الحد:** إعادة بطيئة تذوب بدون هالدليل تنحسب ضربة ثانية. تركناها عمدًا، لأن اللي يتدرب يكرر ضربته من نفس المكان، وحذف ضربة حقيقية أسوأ.
- مجرب على فيديو ممنتج حقيقي واحد باسم ملف متغير: كان يحسب 4 ضربات، والحين وحدة. حد لون الملابس (1.15) مضبوط على نفس الفيديو و3 مقاطع حقيقية.

## Phase 4: physical feasibility and evidence (V4 directive, 2026-12-30)

### Why V3 recommended the glass

- `options.py` asked only "is there time to get behind the landing point?" It added a fixed 0.7 s and never simulated the bounce or the rebound. It did not compare the retreat with the easier shot in front. With no check on sense, a reachable option became "another option".
- The yellow path was **predicted**, not measured and not hardcoded: gravity and air drag continued the path fitted to ball points seen **before** contact. It ended at the first bounce. Nothing after the bounce was calculated, so the film implied a glass ball that had not been checked.
- The film's sentence about the glass was written by hand in the prototype from that option.
- `tactics.py` also offered the glass from position alone, without knowing the depth of the lob. Removed for the middle and near zones.

### What decides now

| Layer | File | What it does |
|---|---|---|
| Glass gate | `clip/physics.py` | Continues every path that fits the measured points through the floor bounce, the back or side glass and the rebound, over a range of bounce values. Checks depth, inside, reaches, before a second bounce, playable rebound, player can get there, worth leaving the net. Result: supported, conditional, unlikely, insufficient. Only `supported` can be suggested |
| Options | `clip/options.py` | 9 candidates (overhead family, gancho, 4 volleys, block, after the bounce, after the glass). Each has contact place, time, distance, direction, whether you keep the net. Unreachable ones are removed before any ranking. A second option is shown only if it is also easy and different |
| Momentum | `clip/physics.py` `coasting` | The body keeps moving during the decision time |
| Split step | `clip/steps.py` | yes, no or unknown from both feet landing together near the opponent's hit. A done split step is never corrected |
| Evidence | `clip/claims.py` | Every claim: id, type, OBSERVED, MEASURED, INFERRED or HYPOTHETICAL, times, source, quality, doubt, other readings, fix, status. Rejected claims never reach the report, the AI or the film |
| AI text | `clip/ai.py` | Gets the glass result; any text or option about the glass is dropped unless it is supported |

Smash, bandeja, vibora and rulo need nearly the same contact place, so reachability cannot separate them. They stay one family, and position picks between them. Bounce values are approximate: the ball rule (rebound 135 to 145 cm from 254) gives the hard-floor value, turf and glass ranges are our assumption.

### The test shot again, from the unedited clip

| Question | Answer | Kind |
|---|---|---|
| Moving at the opponent's hit? | Yes, about 2.3 m/s, left and toward the net | MEASURED |
| Split step? | None visible: the feet never landed together near the hit. 25 fps, so a very small one could be missed | OBSERVED |
| Right direction? | Yes, toward the ball. So direction and running speed were not the problem | MEASURED |
| Racket late? | Hand went up about 0.55 s into the 0.92 s | OBSERVED |
| Really on the backhand side? | Yes from where they stood. Judged against the feet, facing the net, right hand, not by the side of the picture. At contact the ball was close to the line of the chest only because of the lean | MEASURED |
| High backhand volley possible? | Yes at a calm pace, contact around 1.6 to 1.8 m | HYPOTHETICAL |
| Overhead? | Possible only in a hurry (about 2.7 m/s in the time left). So the shot played was a reasonable emergency reply, not a wrong technique by itself | HYPOTHETICAL |
| Glass? | The ball would land about 2.8 m before the glass and in our model would come off it. But the player was 5 m from the glass, moving the other way, with an easier volley. Result: conditional, not suggested | HYPOTHETICAL |
| Technical or tactical? | Preparation first: momentum and a late racket. Shot choice is second. Another reading: they meant to attack an overhead | INFERRED |

One camera, one clip, no coach.

### Hardcoding audit

| Where | Found | Now |
|---|---|---|
| `padel/clip`, `web` | No file names, clip times, clip coordinates or fixed number of mistakes. The file name never reaches the analysis | Same. `tools/blind_eval.py` renames clips and refuses to run beside an answers file |
| Thresholds (`OTHER`, `SAME`, type rules) | Tuned on the same few clips | Still true. Needs new clips |
| AI prompt | No example diagnosis | Same |
| V3 film prototype (outside the repo) | Coach footsteps, times and contact written by hand for this clip | Built from the reading: start, momentum, steps, contact time. The shape of the high backhand volley is still hand made and refuses any other shot. The background clean-up and the narration are still made for this clip |

### Motion capture

- No motion data was downloaded. We found no openly licensed padel volley or overhead set that is clear for a commercial app. PadelVic has padel body data, but its data terms need a written yes from UPC. 3DTennisDS is tennis, and the owner asked for padel only.
- CMU's library may be used inside products per copies of its notice (its own page was not read), but we found no padel in it.
- Best route: film one coach from two or more cameras with written consent, lift to 3D with RTMPose, then retarget to the same body. Remotion was not needed; its free licence covers companies up to 3 people.

## Phase 5: what three unseen clips exposed (2026-12-30)

| Problem | Cause | Now |
|---|---|---|
| Court not found | Wide lens, near service line partly below the picture, black net tape, faint far line | `suggest_bent` in `padel/findcourt.py` searches camera and lens bend together on the raw picture, and checks the floor colour inside and outside the lines. About 25 to 32 s more, only when the normal search is not sure |
| Teammate followed after the player left the picture | The nearest similar person was taken | The others are followed too, and whoever was seen beside the player cannot become the player (`follow.py`) |
| Ducking or getting ready counted as a hit | Fast hand alone was enough | `touch` in `run.py`: seen, heard, silent clip, or unknown. Unknown gives no fault and no cause |
| Volleys named ground | Only swing length was used | Distance from the net is now a sign too (`kind.py`). Our own limits |
| Hit at the very start or end of a clip | Nothing visible before or after | Ignored in the first and last 0.3 s |

Not solved: serve type, contact time off by half a second at times, small far hits, high backhand returns named bandeja. Numbers in [BLIND_TEST.md](BLIND_TEST.md).

Checked again on the six older shots: same types and same faults. Two shot-choice answers that sit near a limit moved ("fine" to "depends", "depends" to "risky") because the court lines are placed up to about 0.2 m differently. A seen miss counts as a real swing, so its faults are still given.

## Phase 6: serve, high returns, pale balls, learning (2026-12-31)

Real clips are the owner's tuning clips, so nothing here is an accuracy figure.

| Problem | Cause | Now |
|---|---|---|
| Serve not a type | No rule for it | `serve` in `kind.py`: stood still before, moved to the net after. Always "probably". No serve faults are judged |
| High return named bandeja with a free-hand fault | Any raised hand counted as an overhead | `high_return`: hand not clearly above the head and the other hand down gives groundstroke, with bandeja as the alternative |
| Ball rarely followed from the opponent | A far ball is pale, so the colour rule missed it, and the search needed sure points next to the racket | `seek` in `flight.py`: compares each dot with the background behind it, then tries every gravity path from an opponent to the player and keeps the one the ball is on in most frames. Replaced by `hunt.py` in Phase 7 |
| Lessons stored, not used | Only shot choice read the library | A lesson per shot type found in the report, marked as general advice |

Tried and dropped: finding small far hits from weak hand moves plus a change in the ball's path. On the tuning clips it found one real hit and five doubtful ones.

Not solved: small far hits, a ball that bounces before the hit or is hidden by players, contact time off by up to half a second at times.

`learn.py` learns the shot type only. Contact time, faults and ball path do not improve by themselves.

Found while re-running all nine player-clips, and fixed the same day:

- A free-hand fault on a real smash came from the pose reader drawing both wrists on one point. Those moments are now skipped, and that shot says "not seen". The other real free-hand fault stays.
- A serve found by the search was lost when the shot was named from its short window. It is now named from the whole clip.
- When forehand and backhand are equally easy, the side that needs less movement comes first.

## Phase 7: balls that bounce or leave the picture, contact time, missed hits (2027-01-01)

Same tuning clips, so still no accuracy figure for real play. "Before" is commit 353b08d9.

| What | Before | After | How it was checked |
|---|---|---|---|
| Incoming ball followed, non-serve shots with a known court place | 4 of 16 | 10 of 16, plus one weak hit that was missed before | Ball crops looked at frame by frame on the new ones |
| Same search on the dots turned upside down, where no real ball exists | – | 0 of 18 accepted | `hunt.trust` was set from this |
| Contact time on five shots timed by eye | off by 0.23 s on average | 0.08 s | Times written from stills before the change |
| Visible hits missed | 3 of 16 | 2 of 16 | A faint swing now counts if the ball itself arrives then. 26 faint swings tried: 1 accepted, and it is a real hit |

How it works (`hunt.py`): try gravity paths from each opponent to the player, straight or with one bounce, and score each with a log-likelihood per frame: a yellow dot exactly where the ball should be counts for it, more so where there are few dots, and an empty place counts against it. Out of the picture counts for nothing, which is what lets lobs through. Clear yellow dots first, then pale ones. The moment the ball leaves its path next to the player is the contact. A seen bounce settles volley or groundstroke, and the measured bounce replaces the assumed one in `physics.py`.

**Synthetic balls** (`tools/ball_synth.py`, drawn on real frames that had no real path; not real accuracy, run before the contact-time and clear-dots-first changes): straight 26 of 27 found, bounced 18 of 24, lobs 13 of 27. 56 of the 57 found were within 0.5 m. Nothing was invented in 27 empty runs.

**Found while re-running every clip, and fixed:** a real smash was named a serve because of a serve-like move next to it (since 353b08d9), and "racket late" was said on lobs where the racket was up well over half a second before the hit.

**Tried and dropped:** a "ball too far from you" fault for volleys. Its one case came from a contact time 0.08 s late; the picture did not show it.

**CourtSense ball model** (TrackNet, private comparison, not in the app): through the same search it gave 5 of 16 alone at its own 384x640 size, and none on the twelve shots of the three newer videos at 720x1280. It found one lob we miss. Code and this model file are MIT, trained on PadelTracker100 (CC BY 4.0, professional match footage). Its YOLO files are AGPL-3.0: not usable in a closed app without an Ultralytics licence.

Not solved: the ball through bodies, very fast balls seen in a few frames, hits outside the picture. Faults that depend on the distance to the ball need contact within about 0.03 s, which 25 frames a second cannot give.
