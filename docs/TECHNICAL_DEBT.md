# Technical debt and risks

| # | Item | Effect | Fix | Priority |
|---|---|---|---|---|
| 1 | No real smash and no phone clip tested (one TV rally only) | Accuracy unknown | Step 1 in the roadmap | P0 |
| 2 | AI calls never made live | Cost and quality are guesses | Run with a key | P0 |
| 3 | No automatic deletion of old videos | Privacy and disk | Retention setting, default to be chosen | P0 |
| 4 | No backup | Data loss | Daily copy and one restore test | P0 |
| 5 | No password reset | Locked-out users; today only `padel account password` | Email link | P0 |
| 6 | One worker thread in the web process | One long match delays every clip | Give clips priority, then a separate worker | P1 |
| 7 | Slow-down counters are in memory | Reset on restart, one server only | Store them when there are two servers | P2 |
| 8 | Guardian agreement is checked but not stored with a date | Weak proof of consent | Save time and wording version | P0 before minors join |
| 9 | Consent wording has no version number | Hard to prove what was agreed | Same fix as 8 | P1 |
| 10 | Full-match pages are Arabic only | English users see Arabic | Translate | P1 |
| 11 | Code comments are Arabic, documents English | Slower for new developers | Keep; explained in CLAUDE.md | – |
| 12 | Model weight and dataset licences | Cannot sell before a legal check. Pro reference figures come from PadelTracker100 | Legal view | P0 before sale |
| 13 | Public repository | Business logic is visible | Owner to decide on private | P1 |
| 14 | 2D joints only | Depth errors, wrong angles from bad views | App abstains; later 3D | P2 |
| 15 | Two chat engines (match and history) | Double upkeep | Merge after the live test | P2 |
