"""Record of a DEAD rule (sell PAXG when dear against gold, buy back at fair). Do not trade it.

It lost 24-27 % in the final test 2025-07..2026-11 while holding PAXG gained 17 %.
core.py and backtest.py are kept exactly as frozen before that test. Known defect: Account.minute can fill at
a limit price that did not trade in that minute; with possible prices the loss is 24 % (research/freeze/fix7.py).
See research/paxg/NOTES.md."""
