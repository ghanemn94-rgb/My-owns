# Blind test

`python tools/blind_eval.py run CLIPS WORK`, then `score answers.csv WORK`. The analysis only gets the player's place, hand and side. Answers are written by a coach who has not seen ours, and kept in another folder.

**State: the tool runs, there is no result.** We have no unseen clips and no coach labels. The six real shots we have were used to tune the rules, so they do not count.

Needed: at least 10 clips, at least one for each case: correct technique, wrong technique, good choice with bad execution, bad choice with good execution, footwork, overhead, volley, glass defence, shallow ball, unclear clip. Fixed phone behind the court, 60 fps, all lines and both glass corners visible, consent from everyone in the picture.

Reported: shot type, agreement with the coach on cause, option, glass and split step, false corrections, impossible and unsupported suggestions, staying quiet on unclear clips, contact time error, time and cost. No percentage below 10 cases.

Not covered yet: ball tracking error (needs ball positions marked by hand) and coach-animation alignment (checked per film by the animation check).

Synthetic negative cases that run today are in `tests/test_read.py`: ball that cannot reach the glass, ball that should go to the glass, ball near the limit, no correction needed, split step already done, ball on the left of the picture but on the racket side, shot out of reach. They show the logic, not accuracy on video.
