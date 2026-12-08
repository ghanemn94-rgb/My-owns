"""Published evidence quoted in the conclusions of REPORT.md.

LIT[market] = list of (sentence, [reference keys]). Every sentence is limited to what was read on
the cited page (or abstract, where refs.py says so) and survived a second, independent check of
the source. Per-day figures are simple arithmetic on the published annual or per-trade numbers.
"""

LIT = {
    "PAXG": [
        ("No published study was found that tests an intraday trading rule on PAXG after costs. The published work measures how "
         "closely PAXG tracks gold: its premium to the London fix has a standard deviation near 67 basis points, and trading costs "
         "explain 70-95% of the deviations, so most of the gap cannot be captured.", ["jaiswal2026"]),
        ("Studies of weekend and market-closure behaviour find no significant lead of PAXG over gold futures during overlapping hours, "
         "and that weekend token moves predict the gold reopening only weakly and close quickly.", ["jung2026", "castello2026"]),
        ("In gold itself the best-documented intraday effect, momentum into the close, is statistically significant in gold futures "
         "but explains about 0.2% of the variation in returns. A timing strategy on a basket of commodity futures earned 4.34% a year "
         "before costs, long and short, which is under 0.02% a day. A second study tested gold futures directly for 2005-2014: "
         "the first half-hour alone predicted nothing, and the best combination earned 2.54% a year before costs, long and short, "
         "about 0.01% a day.", ["baltussen2021", "gao2018"]),
        ("Intraday technical rules in gold have no cost-adjusted support. A study of 66,297 rules on 5-minute spot gold prices "
         "(2008-2014) found one moving-average rule that stayed significant out of sample, but it applied no trading costs; the best "
         "rules of the other moving-average types did not hold up, and silver's turned negative. A study of Chinese gold futures that "
         "did apply costs and a data-snooping test concluded that the apparent predictive power is illusory.",
         ["batten2018", "jin2022"]),
    ],
    "BTC": [
        ("The one study found that tests long-only spot Bitcoin rules with trading costs, an out-of-sample period and a correction for "
         "multiple testing reports that simple trend rules earned about the same as buy and hold over eight years, with better "
         "risk-adjusted results but no statistically significant extra return (at most about 0.03% a day).", ["deprez2024"]),
        ("At short horizons the published net results are negative or zero. Moving-average crossovers on 1- to 30-minute bars lost "
         "money after a 0.1% fee and only matched buy and hold on 60-minute bars. An hourly momentum and reversal study found its best "
         "rule's advantage fell from 4.24 to 0.14 basis points a day at a cost of 2 basis points per side, and the rule chosen on "
         "2016-2020 lost 29.1% before costs in 2021-2025.", ["mroziewicz2026", "wu2026"]),
        ("The best-known time-of-day effect, buying at 21:00 UTC and selling at 23:00 UTC, is reported at 33-41% a year with no "
         "trading costs. One round trip a day at Binance's standard fee costs 0.2% a day, as much as the whole target (about 73% a year before compounding). An earlier study of seven exchanges "
         "found that time-of-day return patterns do not persist.", ["padysak2022", "vojtko2023", "baur2019"]),
        ("Some published results are positive after costs, but none is a long-only spot result at retail fees: a long-short "
         "machine-learning strategy across 40 coins earned 7.1 basis points a day after costs over four months of 2018.", ["fischer2019"]),
        ("Retail outcomes: the Bank for International Settlements estimates that around three-quarters of retail users lost money "
         "on their Bitcoin purchases, and a 2026 study puts the all-in cost of a retail trade on basic exchange interfaces at 2.5% to "
         "more than 8%.", ["auer2022", "rosch2026"]),
    ],
    "STOCKS": [
        ("The most credible intraday effect in U.S. stocks is market intraday momentum (the first half-hour's return predicts the last "
         "half-hour's). It earned 6.7% a year on SPY (1993-2013) and 6.9% a year on equity-index futures before costs, roughly 0.03% "
         "a day, and 4.5% a year on SPY after the bid-ask spread. It trades long and short.",
         ["gao2018", "baltussen2021"]),
        ("The strongest practitioner results come from working papers by one group. Their intraday momentum strategy on SPY earned "
         "9.7% a year after costs without leverage, long and short; the 19.6% headline uses up to four times leverage. Their "
         "opening-range-breakout and VWAP papers report 31-43% a year but rely on four times margin or short selling and assume "
         "commissions of $0.0005-0.0035 per share with no spread or slippage. In the authors' own September 2025 update, the leveraged "
         "SPY strategy made 1.0% in January-August 2025.",
         ["zarattini2024spy", "zarattini2023orb", "zarattini2024sip", "zarattini2023vwap"]),
        ("The session itself pays little. In 1993-2013 the U.S. market's open-to-close leg averaged about 0.38% a month, roughly "
         "0.02% a day, against 0.55% a month overnight, so about 40% of the market's return was earned during the session. Half-hour "
         "return patterns are worth about 3 basis points per half-hour before "
         "costs, long and short, and are negative after the spread. A related study finds that returns rise with a stock's market beta overnight and fall with it "
         "during the trading day, which works against holding high-beta stocks only intraday.", ["lou2019", "heston2010", "hendershott2020"]),
        ("Base rates for day traders: in Taiwan fewer than 1% were predictably profitable after fees; in Brazil 97% of those who "
         "day-traded index futures for 300 days or more lost money; in India 7 in 10 intraday traders in the cash segment lost.",
         ["barber2014", "chague2019", "sebi2024"]),
    ],
}
