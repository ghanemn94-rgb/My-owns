# Round 5: is there more profit in the hours when the money is idle?

Development years 2017-07..2024 only. Nothing was adopted, so the sealed years were not opened for these ideas. The scripts read data from a scratch folder that is not part of the repository.

**1. Stocks during the day** (`day.py`, `day2.py`): same trees as the night model, bought in the morning, sold at 15:55, 10 of the 100 most traded stocks. Gross basis points a day, 2017-20 / 2021-24:

| version | gross | t |
|---|---|---|
| facts include today's opening price, bought at that same price (impossible to trade) | 11.0 / 13.5 | 2.3 / 2.7 |
| nothing from today used, bought in the opening auction | 7.3 / 7.2 | 1.6 / 1.5 |
| with today's gap, trained for and bought at 9:35 | 6.9 / 6.8 | 1.5 / 1.3 |
| nothing from today used, trained for and bought at 9:35 | 3.6 / 2.2 | 0.9 / 0.4 |
| bought at 10:00 | 3.7 / -1.2 | |

A round trip costs about 4 to 5 bp (an estimate from the night costs) and the money is free on about 63 % of days. The best version that can be traded leaves about 0.01 to 0.02 %/day, with t about 1.5 before costs. Rejected.

**2. Stocks with the money left over on fund nights** (`size.py`): 6 % of all money. Adds 0.005 / 0.007 %/day before minimum commissions. Rejected.

**3. Size above 100 %** (`size.py`, borrowing at 6 % a year, an assumption): with an expected 0.20 %/day at full size, 0.30 needs 1.57 times the account. The history then has a drawdown of -59 % and a day of -34 %; in the simulation a fall of more than 60 % within three years has a probability of 47 % (6 % at full size). This is risk, not a better strategy. Not offered.
