# Technical debt and risks

| # | Item | Effect | Fix | Priority |
|---|---|---|---|---|
| 1 | Seven real overheads tested, all from one high 25 fps camera; no phone clip and no confirmed mistake yet | Accuracy unknown | Step 1 in the roadmap | P0 |
| 2 | AI calls never made live | Cost and quality are guesses | Run with a key | P0 |
| 3 | Old videos: built. Each account chooses never, 30, 90 or 365 days; default never | Owner may want a shorter default | Decide before launch | P2 |
| 4 | Backup: built (`padel backup`, `padel restore`, daily with `PADEL_BACKUP_DIR`). Restore tested on synthetic data | A copy on the same disk is not enough | Point it to another disk or service when hosting is chosen | P0 at hosting |
| 5 | Password reset: built, sent only to a local test mail server so far. `padel account link EMAIL` works without email | Needs a mail service | Set `PADEL_MAIL`, `PADEL_MAIL_FROM`, `PADEL_URL` | P0 at hosting |
| 6 | One worker thread in the web process | One long match delays every clip | Give clips priority, then a separate worker | P1 |
| 7 | Slow-down counters are in memory | Reset on restart, one server only | Store them when there are two servers | P2 |
| 8 | Guardian agreement now stored with date and wording version, from migration 3 on | Earlier agreements have no date | Ask again at the next edit | P2 |
| 9 | Consent wording version is `TERMS` in `padel/config.py` | Someone must change it when the text changes | Checklist before a release | P2 |
| 10 | Match reports are stored in Arabic and translated when shown (`padel/lang.py`). The match coach video speaks Arabic only | A new fixed sentence needs a line there | `tests/test_english.py` catches most gaps | P2 |
| 11 | Code comments are Arabic, documents English | Slower for new developers | Keep; explained in CLAUDE.md | – |
| 12 | Model weight and dataset licences | Cannot sell before a legal check. Pro reference figures come from PadelTracker100 | Legal view | P0 before sale |
| 13 | Public repository | Business logic is visible | Owner to decide on private | P1 |
| 14 | 2D joints only | Depth errors, wrong angles from bad views | App abstains; later 3D | P2 |
| 15 | Two chat engines (match and history) | Double upkeep | Merge after the live test | P2 |
