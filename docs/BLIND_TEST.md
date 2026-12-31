# Blind test

Put the new clips in an empty folder, then `python tools/blind_eval.py find CLIPS WORK` (finds the near players, writes `taps.csv` and a picture to check), `run CLIPS WORK` (writes `frozen.json` with the version and a hash of every answer), then `score answers.csv WORK`. `find` was run on three old clips: five of six picks were right and one was an opponent, so check the picture. The analysis only gets the player's place, hand and side. Answers are written by a coach who has not seen ours, and kept in another folder.

**State: one small real run (2026-12-30), no accuracy figure.** Three unseen clips from the owner, two players in each. The pushed version ran on them unchanged and its answers were frozen before anyone looked at the clips. The comparison is Claude's viewing of stills, not a coach's. The clips are private and are now tuning clips, so they cannot be used blind again.

| 16 hits visible by eye | Unchanged version | After the fixes, same clips |
|---|---|---|
| Found within 0.35 s | 9 | 10 |
| Found, about half a second off | 3 | 3 |
| Missed | 4 | 3 |
| Moves that were not hits | 5 shown as hits | 4: three now say "not sure you hit it" and give no fault, one still shown as a hit |
| Four volleys | 1 named volley, 3 named ground | 3 named volley, 1 named ground |
| Court lines | Found in none | Found in all three, checked by eye |
| Followed the right player | Jumped to the teammate in one | No shared frames in any |

The right column is tuning, not a test. What the run exposed. Fixed on 2026-12-31 (tuned on these same clips): serves are a type now, and the high backhand return is no longer named bandeja. Still wrong: some contact times are half a second off, small far hits are missed, and the ball is followed from the opponent in only 4 of the 17 shots whose place on court is known.

Still needed: at least 10 new clips with coach labels, at least one for each case: correct technique, wrong technique, good choice with bad execution, bad choice with good execution, footwork, overhead, volley, glass defence, shallow ball, unclear clip. Fixed phone behind the court, 60 fps, all lines and both glass corners visible, consent from everyone in the picture.

Reported: shot type, agreement with the coach on cause, option, glass and split step, false corrections, impossible and unsupported suggestions, staying quiet on unclear clips, contact time error, time and cost. No percentage below 10 cases.

Not covered yet: ball tracking error (needs ball positions marked by hand) and coach-animation alignment (checked per film by the animation check).

Synthetic negative cases that run today are in `tests/test_read.py`: ball that cannot reach the glass, ball that should go to the glass, ball near the limit, no correction needed, split step already done, ball on the left of the picture but on the racket side, shot out of reach. They show the logic, not accuracy on video.
