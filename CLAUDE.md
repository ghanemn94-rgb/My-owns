# Grow padel

AI padel coach. Python 3.12+, FastAPI, SQLite, Jinja, plain JavaScript. Start with `docs/CURRENT_STATE.md`.

## Commands

```bash
pip install -e '.[dev]'
padel serve --accounts      # with accounts; without the flag, one owner
padel key                   # Mac: store the Claude key in Keychain and try it
padel learn                 # what it learned from corrections; --now tries, --undo goes back
padel usage --days 30       # AI spending
padel backup FOLDER         # checked copy; `padel restore COPY EMPTY_FOLDER` brings it back
python -m pytest -q tests/test_clips.py     # run files in parallel; the whole suite is slow
python tools/economics.py   # cost tables
```

## Map

- `padel/clip/`: one short shot. `padel/pipeline.py` and the rest of `padel/`: full matches.
- `padel/knowledge/kb.json`: built elsewhere from the coaching files. Do not edit by hand.
- `padel/library/`: coaching library and the rules that choose a shot (`decide.py`). How it works: `docs/data/KNOWLEDGE_ENGINE.md`.
- `padel/dna.py`, `padel/kpi.py`, `padel/training.py`: profile, stroke and court numbers, plan. `padel/coach/`: AI text and chats.
- `padel/learn.py`: learns the shot type from players' corrections. A version is used only if it beats the last one on clips it did not learn from.
- `web/`: pages. `padel/lang.py` (match reports) and `web/i18n.py`: English and Arabic. Code comments are in Arabic.

## Rules

- **The repository is public.** Never commit video, audio, player data, keys or databases.
- Never invent a measurement, contact point or score. Return unknown with a reason.
- Level is the player's own Playtomic number (`padel/coach/level.py`). Never estimate one.
- No quizzes, Padel IQ or decision tests.
- Migrations in `padel/db.py` only add. Never reset or delete existing data.
- Every query filters by `owner_id`. Every AI call goes through `Budget`.
- Text for players: short, simple Saudi Arabic, plus English. Keep the current design.
- No paid service, publishing, or message to anyone without the owner's approval.
- Do not call something working unless it was run. Say synthetic or real.
