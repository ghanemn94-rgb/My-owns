CRYPTO BOOK + TOTAL PORTFOLIO, frozen before the crypto holdout (2025-07-01..2026-11-30) is read.
1. Sleeves (rules in each strategy.py docstring): xs gross 2.0; trend T20_LO 50% vol target; listing mult 1.0; dip 1/15 per name.
   Qualification rule set beforehand: confirm Sharpe >= 1.0 net. All four pass in the REALISTIC version too (confirm Sharpe: xs 1.64, trend 1.13, listing 1.31, dip 1.38). collapse, bounce, ML, PAXG and BTC sleeves are not used.
2. Capital weights (multipliers on each sleeve's published return): xs .465, trend .48, listing .54, dip .27. = inverse design vol with dip halved and listing cut by a third, scaled to 1.5 %/day design vol. Source: statistics reviewer, dev data only.
3. HEADLINE = realistic version: xs 1h extra delay + 1.5x costs; trend 1h extra delay + 2x costs; listing 2x costs; dip 10 bp trade-through, marked to market on 5m closes. The base version is reported next to it.
4. Non-crypto perps excluded with work/final/tradfi.json (weekend-volume rule, no prices used).
5. Total = 50 % capital US system (full_inv_cash: real SQQQ/SOXS prices, measured spreads, commissions, 1-min delay; Apr-Dec 2026 causal version) + 50 % crypto book, rebalanced daily, calendar days.
6. Pass rule: crypto book Sharpe > 0.8 and at least 3 of 4 sleeves positive in the realistic version. Expectation written down beforehand: crypto book Sharpe about 1.7 (0.5-2.8), about 0.13-0.19 %/calendar day at this size.
7. If it fails, the final answer is the US system alone and the failure is reported.
8. Known before opening, from three dev-only reviewers: dip lost 72 % of its own equity intraday on 2021-05-19 at full size (hence half weight); a 10-name cap with pessimistic fill order removes most of dip's edge (confirm Sharpe 0.45); trend is partly long-alt beta; listing depends on the number of new listings; confirm Sharpe was visible during parameter sweeps, so it is not clean out-of-sample.
9. The mean-reversion and ML searches were still running when this was frozen. Whatever they find is NOT added to this book.
10. No parameter, weight or exclusion changes after the holdout is read. The base version is printed only for comparison.
