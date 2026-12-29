# Unit economics

Rerun: `python tools/economics.py`. Every input is in that file and marked measured, price or guess. USD 1 = SAR 3.75.

## Cost of one action

| Action | Expected | Hard limit | Basis |
|---|---|---|---|
| Short clip, AI part | SAR 0.22 | SAR 1.31 | Input counted by the app (3,600 to 5,700 tokens), output guessed at 1,800 |
| Question to the coach | SAR 0.11 | Monthly cap | Guess: 5,000 in, 500 out |
| Clip without AI | SAR 0 | | CPU only |
| Full match | not measured | USD 6 | Limit in code |

**No live call has been made yet**, because there is no API key here. The first 10 real clips will replace these guesses.

Prices: Opus 5.6 is USD 4 in and USD 20 out per million tokens. Sonnet 5.6 is half that ([official prices](https://platform.claude.com/docs/en/about-claude/pricing), read 2026-12-29). Using Sonnet would halve the AI line, but only after a quality comparison.

## Against the targets

| Target | Expected | |
|---|---|---|
| SAR 0.50 for a short analysis | 0.22 | Likely met |
| SAR 1 to 5 of AI per active user a month | 0.44 free, 4.01 subscriber | Within range |
| SAR 8 total per active user a month | 1.2 to 2.2 from 500 registered; 6.5 at 100; 11.7 at 50 | Not met with 50 users, because the server is a fixed cost |

## Scenarios, SAR a month

Guesses: 40% of registered are active, 5% pay SAR 29. A free user sends 2 clips. A subscriber sends 8 clips and 20 questions. Payment on our website, not in an app store. No salaries, tax or marketing.

| Registered | Active | Free | Paying | Clips | AI | Server | Storage | Fixed | Payment fees | Total | Per active | Income | Net |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 50 | 20 | 18 | 2 | 52 | 16 | 155 | 1 | 60 | 3 | 235 | 11.74 | 58 | -177 |
| 100 | 40 | 35 | 5 | 110 | 36 | 155 | 1 | 60 | 8 | 260 | 6.50 | 145 | -115 |
| 500 | 200 | 175 | 25 | 550 | 178 | 155 | 6 | 60 | 41 | 440 | 2.20 | 725 | 285 |
| 1,000 | 400 | 350 | 50 | 1,100 | 355 | 155 | 12 | 60 | 83 | 665 | 1.66 | 1,450 | 785 |
| 5,000 | 2,000 | 1,750 | 250 | 5,500 | 1,775 | 155 | 59 | 60 | 413 | 2,463 | 1.23 | 7,250 | 4,787 |
| 10,000 | 4,000 | 3,500 | 500 | 11,000 | 3,550 | 155 | 119 | 60 | 826 | 4,711 | 1.18 | 14,500 | 9,789 |
| 100,000 | 40,000 | 35,000 | 5,000 | 110,000 | 35,505 | 1,240 | 1,188 | 60 | 8,262 | 46,256 | 1.16 | 145,000 | 98,744 |

What moves the result most: the paying share, then clips per free user. In an app store, fees would be about 15% instead of about 6%.

## Subscription and API are different

- Claude Ultra includes **USD 200 of API credit a month**, and Max USD 100. The credit must be claimed by linking a Console organization, works for the API and Agent SDK, does not cover Claude Code, and does not roll over ([official page](https://platform.claude.com/docs/en/about-claude/api-credits-for-subscribers)). A new subscriber waits 7 days.
- If this account has Ultra, the pilot's AI could cost no extra cash. **The plan on this account was not checked.**
- Economic cost stays: the credit is worth SAR 750 a month even when no cash leaves.

## Budgets

SAR 100 proof, SAR 500 MVP, SAR 500 a month pilot are planning limits, not permission to spend. **Spent on services so far in this work: SAR 0.** Claude Code use is part of the owner's subscription and was not measured.

The app stops AI for everyone at USD 130 a month (about SAR 490). Change it with `PADEL_MONTH_USD`.

## Pricing hypotheses, not decided

| Plan | Price | AI cost at the guessed use |
|---|---|---|
| Free, 3 analyses a month | 0 | 0.65 if all are used |
| Player | SAR 29 | about 4 |
| Pro | SAR 39 to 59 | depends on full matches, not measured |
| Elite | SAR 99 | not modelled |
| Coach | SAR 199 | not modelled |
| Club | custom | not modelled |

Plan limits are not built. The app has one daily limit for everyone.
