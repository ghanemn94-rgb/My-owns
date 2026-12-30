# Knowledge engine: population and measurements

Built by `tools/library_eval.py`. Do not edit by hand. Every situation and question here is **synthetic**, written by us.
These numbers show that the engine keeps its own rules. They do **not** show that the advice is right in a coach's eyes, or that it wins points. No coach has reviewed anything, and no labelled real shots exist to measure against.

## What is in it, by review state

| Kind | Items | Target | Draft | AI-generated, unverified | Source-supported | Coach-reviewed | Approved | Rejected | Deprecated |
|---|---|---|---|---|---|---|---|---|---|
| technique | 48 | 25 | 0 | 0 | 48 | 0 | 0 | 0 | 0 |
| mistake | 182 | 250 | 0 | 4 | 178 | 0 | 0 | 0 | 0 |
| cause | 52 | 250 | 0 | 52 | 0 | 0 | 0 | 0 | 0 |
| correction | 182 | 250 | 0 | 4 | 178 | 0 | 0 | 0 | 0 |
| drill | 168 | 150 | 0 | 11 | 157 | 0 | 0 | 0 | 0 |
| scenario | 105 | 100 | 0 | 0 | 105 | 0 | 0 | 0 | 0 |
| metric | 10 | – | 0 | 10 | 0 | 0 | 0 | 0 | 0 |
| study | 50 | 50 | 0 | 0 | 50 | 0 | 0 | 0 | 0 |
| video | 258 | 100 | 0 | 1 | 257 | 0 | 0 | 0 | 0 |
| plan | 10 | – | 0 | 10 | 0 | 0 | 0 | 0 | 0 |
| dataset | 6 | – | 0 | 4 | 2 | 0 | 0 | 0 | 0 |
| rule | 93 | – | 0 | 1 | 92 | 0 | 0 | 0 | 0 |
| term | 77 | 30 | 0 | 77 | 0 | 0 | 0 | 0 | 0 |
| movement | 19 | 15 | 0 | 0 | 19 | 0 | 0 | 0 | 0 |
| indicator | 76 | 100 | 0 | 27 | 49 | 0 | 0 | 0 | 0 |
| action | 30 | – | 0 | 30 | 0 | 0 | 0 | 0 | 0 |
| choice | 37 | 30 | 0 | 0 | 37 | 0 | 0 | 0 | 0 |
| zone | 9 | – | 0 | 6 | 3 | 0 | 0 | 0 | 0 |
| phase | 14 | – | 0 | 0 | 14 | 0 | 0 | 0 | 0 |
| **All** | 1426 | | 0 | 237 | 1189 | 0 | 0 | 0 | 0 |

"Source-supported" means an outside source says it. It does not mean a person checked it. "AI-generated, unverified" is our own wording, adaptation or link.
Visible signs are held in two places: 76 indicators and one inside each of the 182 mistakes.

## Decision engine

| Measure | Result |
|---|---|
| Situations tried | 2304, every mix of me, opp, height, time, balance, bounced, depth |
| Got at least one supported option | 888 of 2304 (39%) |
| No shot in the library fits | 1040 |
| Refused as impossible | 0 |
| No suggestion, because evidence is short | 376. In 288 of them a shot is possible but no rule in the library prefers one, so none is suggested |
| Confidence "supported" | 888 of 888 (100%). The rest are partial |
| More than one option given | 478 of 888 (54%) |
| Suggested first with no reason from the library | 0 |
| Options that break one of their own physical needs | 0 |
| Options used at least once | 14 of 30 |
| Time for one decision | median 1.1 ms, slowest 1.7 ms |
| AI calls | 0 |

## Search

15 of 20 new questions had a right kind of answer in the first five. On the first run, before rule questions were given more weight, it was 15 of 20. Missed now: كم مرة لازم تنط الكورة قبل ما أضربها; هل أقدر أرد الإرسال قبل ما ينزل; how high is the net; ball hit the fence after my serve; when should I leave the ball for the glass.
One full evidence summary takes 6 ms (median) with no AI call. The whole library is 4.4 MB.

Not covered yet, on purpose, because no source in the library describes the answer well enough: a ball in the air while you are at the back, and a bounced ball when you are right at the net. The engine says it has no shot for them.

## Technique phases

Each shot is read through 14 phases. Phases with no wording of their own for a shot fall back to the general description and say so.

| Phase | Shots without their own text, of 48 |
|---|---|
| Starting position | 46 |
| Seeing the shot | 48 |
| Anticipation | 48 |
| Split step | 48 |
| First movement | 48 |
| Adjustment steps | 15 |
| Preparation | 18 |
| Loading | 27 |
| Racket to the ball | 16 |
| Contact | 14 |
| Follow-through | 17 |
| Slowing down | 48 |
| Recovery | 23 |
| Ready again | 48 |

## Conflicts

45 pairs of choice rules can apply together and disagree about one option. The engine shows both reasons. The list is in `/admin/kb`.
