# Coach V5: voice, character, movement, film

Written 2026-12-30. Every line says what was really run. "Seen" means looked at by Claude in still frames, not by a coach.

## Status

| Part | Status | Proof |
|---|---|---|
| Voice providers, choice page (`/voices`), choice saved without code | Implemented and tested | `tests/test_voices.py`, opened in a browser |
| Nine Arabic voices, same script and shot names | Generated for real | The owner chose `coach-d` on 2026-12-30 and approved its fixed pronunciation sample. It is the default |
| Azure, ElevenLabs, OpenAI voices | Written from their documentation, **never run** | No keys. Waiting on the owner |
| Film sound: −16 LUFS, peak under −1.5 dBTP, court sound goes down under speech | Implemented and tested | Measured with `padel/clip/sound.py: loud()` |
| 3D coach: body, cloth, racket, cap | Prototype, outside the app. Seen front, side, back | `coach-v5.glb` opens with five named movements |
| Split step, lateral steps, high backhand volley, recovery | Procedural (drawn by code). Passed the automatic checks. **Not motion capture, not checked by a coach** | `padel/motion/library.json` |
| Video to 3D movement (MediaPipe, clean-up, retarget) | Prototype. One 1.3 s side step from one licensed clip | Left and right swapped after frame 80, so the rest was cut |
| Motion library tables for Supabase | Ran on a local Postgres only. The app itself stays on SQLite and reads the manifest | `supabase/test.sql` |
| `smash-v5.mp4` | Prototype, one shot only. Seen frame by frame in samples | Not inside the app |

## What was wrong in V4

| Weak point | Cause found | What changed |
|---|---|---|
| Robotic voice | A small voice model reading formal Arabic | Studio voice with a Najdi fine-tune. The choice is the owner's |
| Simple character | Hand-built body with flat colours | MakeHuman body and clothes, own colours, simulated cloth |
| Stiff movement | Hips too low the whole time, trunk too upright | Hips raised and lean increased, using ranges read from a real player in a licensed clip |
| Racket | Closed throat and a plain rim | 45.5 cm, open throat, frame and bumper, grip tape, contact point on the face |
| Basic graphics | Thin lines on top of the players | Shapes lie on the court, under the feet, fixed colour meaning |

## Second pass, 2026-12-30 (`smash-v5b.mp4`)

- Voice `coach-d`. English shot names are written in Latin letters for the voice only.
- Light placed so the coach's shadow falls like the real player's. More folds in the cloth. The coach goes through the same 1280×720 picture, softness and grain as the footage.
- Footprints: white edge, bigger, old ones fade.
- Movement, from notes taken while watching a published match (principles only, no player's motion copied): feet planted earlier before contact, free hand opens back, on the toes when ready, recovery starts sooner. Still procedural and not checked by a coach.
- Wrist corrected 2026-12-30: the hand was bent about 90° back in the first two films, with the palm toward the net on a backhand. Now the back of the hand faces the net and the wrist bends 14° at contact, 35° at most elsewhere. The movement study found it, not a coach.
- Small holes where the shorts showed through the shirt are painted over after drawing (`specks.py`).

## Strokes modelled on instructional videos, 2026-12-31

Seven strokes now have a drawn movement: bandeja, flat smash, vibora, forehand and backhand off the back glass, forehand and backhand volley. They are previews outside the app, not yet accepted by the owner.

- Source: times and poses read by eye from paused frames of coaches' videos. No footage, tracing or pose data is used. Angles are about 15 degrees either way.
- Drawn by code, not motion capture. The ball path is synthetic. No coach has checked them.
- Thin sources: the flat smash, the back-glass backhand (one player) and the backhand volley (order and poses only, so its times are our own choice). The timing of single steps is our own in every stroke.
- Checked by number: the ball meets the racket centre at contact, and planted feet move less than 2 cm. Checked by eye: stills at 16 moments from two or three sides against the notes.
- Known flaws: one leg is stretched by up to 7 cm for part of the back-glass backhand finish, and up to 6 cm in the forehand.

## Colours in the film

Blue `#38BDF8` what we saw. Red `#FF625F` the problem. Green `#22C982` the correction. Yellow `#FBBF24` depends, or look here. Dark `#101827`. Font Alexandria (OFL).

The place of each blue footprint is measured. Its angle follows the direction of travel, because the pose model gives no reliable toe direction.

## Licences

| Thing | Licence | Commercial use | Note |
|---|---|---|---|
| VoxCPM2 | Apache-2.0 | Yes | Training data not described |
| Fasee7 Najdi Small | Apache-2.0 | Yes | Same note |
| NAMAA Saudi TTS, Chatterbox | MIT | Yes | Same note |
| Supertonic 3 | OpenRAIL-M | Yes, with use limits | Read the limits before launch |
| Left out: NAMAA V2, Habibi-TTS, Magpie Saudi | Non-commercial | No | Not used |
| MakeHuman body, clothes, shoes, hair | CC0 | Yes | Older package metadata of the same files says AGPL. The later CC0 notice is what we rely on. Logos and stripes were removed |
| Blender | GPL (the tool only) | Yes | Films made with it are ours |
| RN7 Padel Nations Cup clip | CC BY 3.0 | With credit | Confirm the exact file page before use in a product |
| Cap, racket, four movements | Ours | Yes | |

## Tools looked at and not used

| Tool | Why |
|---|---|
| Mixamo | Needs an account. No padel movement |
| DeepMotion, Rokoko, Move AI | Paid or limited free plans, and footage goes to them |
| BlenderKit, Sketchfab | Needs an account for downloads. Every model has its own licence |
| FreeMoCap | Needs several cameras |
| BONES-SEED | Needs an account and a statement about company income |
| ara3d export tool | Not run. Only its CC0 data files were read |

DeepMotion, Rokoko, Move AI, BlenderKit and Sketchfab terms were not read in full. Check them before any use.

## Limits

- One shot, one camera, 1280×720 at 25 frames. The 1080 picture is enlarged from that.
- The coach is an illustration. It is not a measurement of what the player must do.
- Loose cloth is only in the film. The GLB has the clothes without it.
- 5 of the 40 target movements exist. Bandeja, vibora, smash, forehand volley and defence have none.
- A real library needs a coach or a good player filmed with written consent.

## Time and cost (measured once, 4 CPU cores, no graphics card)

| Step | V4 | V5 |
|---|---|---|
| Drawing the coach | 1067 s, 132 pictures | 2170 s, 131 pictures, 882×1092. Other jobs were running for part of it. Alone it was 13 to 14 s a picture |
| Cloth | None | 14 to 27 s, before drawing |
| Narration | Seconds | 199 s for five lines, plus 80 s for one line said again |
| Putting the film together | Not measured apart | 97 s for one shape |
| Paid services | 0 | 0 |

Second pass: drawing 2582 s for 131 pictures, about 20 s a picture. Voice about 5 minutes for three takes of five lines. One film shape about 2 minutes.

Third pass (corrected wrist): 1088 s for 130 pictures, about 8 s a picture, with other jobs running for part of it. The picture is drawn at 588×728 instead of 882×1092 and 10 samples instead of 14. The film passes everything through the 1280×720 footage anyway, so the extra size was lost. Compared side by side with the second pass by eye: no visible loss. One shape of the film: 116 s.

Now about 25 to 30 minutes for one film with the voice, was 40 to 55. Too slow for the app without a graphics card.

Estimates in USD and SAR (3.75). The machine price is an assumption, 0.20 USD an hour for four cores. It was not checked with any host.

| | USD | SAR |
|---|---|---|
| One film, machine time | 0.13 | 0.50 |
| Player who gets 4 films a month | 0.53 | 2.00 |
| Local voice | 0 | 0 |
| Azure voice, per minute of speech | about 0.012 | about 0.05 |
| ElevenLabs, per minute | about 0.15 | about 0.56 |
| Storage of one film, 11 MB | under 0.01 a month | under 0.01 |
| Character, one time | 0 | 0 |
| Movement drawn by code | 0, plus work time | 0 |
| Filming a coach for real motion capture | Not priced. Needs a quote | |

## Files outside the repository

In the project folder `app-mvp1/v5/`: films in three shapes, a phone copy, a preview, narration alone, the before and after video, the coach in GLB and with a clear background, and the voice samples. Scripts are in `app-mvp1/coach3d-prototype/v5/`.
