# How the AI uses the library

| Part | Uses it how | State |
|---|---|---|
| Player coach chat (`/players/{id}/coach`) | Gets a small packet for each question, and its answer links to library pages | Tested with a **fake** AI client. Never run live |
| Clip report | Mistakes, causes and drills by shot. Admin edits and rejections reach it | Tested |
| Root cause | `caused_by` links, each with a way to check it on court | Tested |
| What If and scenarios | Scenarios on library pages, including the 12 older cards | Tested |
| Decision engine (`padel/library/decide.py`) | No AI. The coach packet adds official rules when the question is about rules, and choice rules and movements otherwise | Tested with a fake client |
| Player DNA and plan | The player's repeated mistakes choose the drills for a session of 10 to 60 minutes, a week, 4 or 6 weeks | Tested |
| Partner chemistry | Pair mistakes and scenarios are in the library | Content only. No measurement of a pair |
| Full match chat (`padel/coach/chat.py`) | Not connected. It keeps its own drills | Open |

## From question to answer

1. Clean the Arabic or English and find shot names (`search.py`).
2. If the question is too short, look at the one before it.
3. Full-text search in SQLite, then rank by how much of the question matched.
4. Add mistakes already seen in the player's clips.
5. Follow links: cause, correction, drill, scenario, study.
6. Drop drills that load a reported injury, or need more people or a court. Pain now means no drills.
7. Write the packet with a label on each note: two or more coaches agree, one coach, a study, sources disagree.
8. Send it with the player's data through the existing `Budget`.
9. Turn `[k1]` into a link. Remove ids that do not exist.
10. Mark numbers that are neither in the player's data nor in the packet.

The AI is told to keep apart: seen in the clips, said by coaches or studies, a possible cause, and its own general idea.

## Search quality

"Hit" means a right page is in the first five. Run on 2026-12-29 on 271 items.

| Method | 24 questions used while building | 20 new questions |
|---|---|---|
| Full-text search (in the app) | 24 | **16** |
| Free multilingual model (e5-small) | 22 | 17 |
| Both together | 24 | 18 |

The questions are ours, not from real players, so this is a small check. The model adds two hits in 20 and costs about 135 MB and new packages. **Decision: keep full-text search**, and look again when real questions exist. Postgres would hold the vectors with `pgvector`; no column was added for it.
