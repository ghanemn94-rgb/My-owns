"""Plain-language rule descriptions, suitable conditions and source keys for every tested strategy.

Each entry: (suitable market conditions, entry trigger, exit and stop-loss rules, [reference keys]).
Entry / exit are functions of the parameter set that was selected in-sample, so the text always
describes exactly the variant whose out-of-sample numbers are reported.
"""


def tfs(tf):
    return "1 h" if tf == 60 else f"{tf} min"


def hm(minute):
    return "%02d:%02d" % (minute // 60 % 24, minute % 60)


ATR = "ATR(14)"

CRYPTO = {
    "EMA cross trend scalp": (
        "Established intraday uptrend with follow-through; whipsaws in ranges",
        lambda p: f"EMA({p['fast']}) crosses above EMA({p['slow']}) on {tfs(p['tf'])} bars while price is above EMA(200)",
        lambda p: f"Exit when EMA({p['fast']}) falls below EMA({p['slow']}) or after 24 h. Stop {p['k']:g} x {ATR} below the signal close",
        ["hudson2021", "mroziewicz2026", "deprez2024"]),
    "MACD histogram momentum": (
        "Momentum turning up inside a larger uptrend",
        lambda p: f"MACD(12,26,9) histogram crosses above zero on {tfs(p['tf'])} bars with price above EMA(200)",
        lambda p: f"Exit when the histogram turns negative or after 24 h. Stop {p['k']:g} x {ATR} below the signal close",
        ["hudson2021", "deprez2024"]),
    "Supertrend flip": (
        "Persistent trends lasting many hours; loses in choppy ranges",
        lambda p: f"Supertrend(10, {p['mult']:g}) on {tfs(p['tf'])} bars flips from down to up",
        lambda p: "Exit when Supertrend flips back down (the Supertrend line acts as a trailing stop, checked on bar close) or after 3 days",
        ["practitioner", "deprez2024"]),
    "Donchian channel breakout": (
        "Volatility expansion and multi-hour trends; false breakouts in ranges",
        lambda p: f"{tfs(p['tf'])} close above the highest high of the previous {p['n']} bars",
        lambda p: f"Exit on a close below the {max(p['n'] // 2, 5)}-bar low or after 3 days. Stop {p['k']:g} x {ATR} below the signal close",
        ["hudson2021", "deprez2024"]),
    "ADX + DI trend entry": (
        "Strong directional moves (ADX high); few signals in quiet markets",
        lambda p: f"+DI crosses above −DI on {tfs(p['tf'])} bars while ADX(14) is above {p['thr']}",
        lambda p: f"Exit when −DI is back above +DI or after 24 h. Stop 2 x {ATR} below the signal close",
        ["wilder1978", "hudson2021"]),
    "Heikin-Ashi continuation": (
        "Smooth one-directional moves; fails when candles alternate",
        lambda p: f"Second green Heikin-Ashi candle after a red one on {tfs(p['tf'])} bars, no lower wick, price above EMA(50)",
        lambda p: f"Exit on the first red Heikin-Ashi candle or after 24 h. Stop {p['k']:g} x {ATR} below the signal close",
        ["practitioner"]),
    "Bollinger squeeze breakout": (
        "Quiet, compressed ranges that resolve upward",
        lambda p: f"{tfs(p['tf'])} close above the upper Bollinger band (20, 2) right after band width was in its lowest {int(p['q'] * 100)}% of the last 120 bars",
        lambda p: "Exit on a close below the 20-bar average or after 48 bars. Stop at the 20-bar average at entry",
        ["bollinger2001", "hudson2021"]),
    "NR7 narrow-range breakout": (
        "Contraction followed by expansion",
        lambda p: f"{tfs(p['tf'])} close above the high of the previous bar, when that bar had the narrowest range of the last 7",
        lambda p: f"Target {p['rr']:g} x risk above the signal close (risk = signal close minus stop). Stop at the low of the narrow bar. Time exit after 12 bars",
        ["crabel1990"]),
    "Volume-spike momentum ignition": (
        "News or liquidation bursts with continuation",
        lambda p: f"{tfs(p['tf'])} bar with volume above {p['mult']:g} x the 20-bar average, body above 1 x {ATR}, close in the top quarter of the bar",
        lambda p: f"Time exit after {p['hold']} bars. Stop at the low of the signal bar",
        ["chu2020", "jaquart2021"]),
    "Taker-buy order-flow imbalance": (
        "Aggressive buying pressure in liquid hours",
        lambda p: f"Taker-buy share of volume over the last three {tfs(p['tf'])} bars above {int(p['thr'] * 100)}%, volume above 1.5 x average, price above EMA(20)",
        lambda p: f"Time exit after {p['hold']} bars. Stop 2 x {ATR} below the signal close",
        ["albers2021", "silantyev2019"]),
    "RSI(2) pullback in uptrend": (
        "Shallow dips inside an uptrend; dangerous in trend reversals",
        lambda p: f"RSI(2) below {p['thr']} on {tfs(p['tf'])} bars while price is above SMA(200)",
        lambda p: f"Exit on a close above SMA(5) or after 24 bars. Stop {p['k']:g} x {ATR} below the signal close",
        ["connors2008", "kitron2026"]),
    "Bollinger lower-band reversion": (
        "Range-bound markets; loses in sustained sell-offs",
        lambda p: f"{tfs(p['tf'])} close below the lower Bollinger band (20, {p['k']:g})" + (" with RSI(14) below 30" if p["use_rsi"] else ""),
        lambda p: f"Exit when price is back at the 20-bar average or after 36 bars. Stop 2.5 x {ATR} below the signal close",
        ["bollinger2001", "kitron2026"]),
    "Keltner channel reversion": (
        "Range-bound markets; loses in sustained sell-offs",
        lambda p: f"{tfs(p['tf'])} close more than {p['k']:g} x ATR(20) below EMA(20)",
        lambda p: "Exit when price is back at EMA(20) or after 36 bars. Stop 2 x ATR(20) below the signal close",
        ["practitioner", "kitron2026"]),
    "Stochastic oversold cross": (
        "Pullbacks inside an uptrend",
        lambda p: f"Stochastic %K(14,3) crosses above %D below 20 on {tfs(p['tf'])} bars with price above SMA(200)",
        lambda p: f"Exit when %K is above 80 or after 24 bars. Stop {p['k']:g} x {ATR} below the signal close",
        ["practitioner", "hudson2021"]),
    "Short-horizon z-score reversal": (
        "Sharp drops on thin liquidity that snap back",
        lambda p: f"{p['n']}-bar return on {tfs(p['tf'])} bars below −{p['z']:g} standard deviations (500-bar volatility)",
        lambda p: f"Time exit after {p['hold']} bars. Stop 4 x {ATR} below the signal close",
        ["kitron2026", "denicola2021", "jaquart2021"]),
    "Volume-climax reversal": (
        "Capitulation spikes; fails when selling continues",
        lambda p: f"Down bar on {tfs(p['tf'])} bars with volume above {p['mult']:g} x average and a fall of more than 2 x {ATR}",
        lambda p: f"Target: half of the bar's fall recovered. Stop 0.5 x {ATR} below the bar low. Time exit after {p['hold']} bars",
        ["caporale2019", "kitron2026"]),
    "Volatility-scaled dip buy": (
        "Rising or sideways market with deep intraday dips; large losses in crashes",
        lambda p: f"Price closes {p['kdip']:g} x D below its 24-hour high, where D is the daily volatility (7-day standard deviation of 5-minute returns, scaled to one day); 5 min bars",
        lambda p: f"Target: {0.5 * p['kdip']:g} x D above the signal close. Stop: {p['kdip']:g} x D below the signal close. Time exit after 24 h",
        ["practitioner", "kitron2026"]),
    "VWAP reclaim with volume": (
        "Intraday reversal up through the day's average price",
        lambda p: f"{tfs(p['tf'])} close crosses above the day's VWAP (anchored 00:00 UTC) on volume above {p['volmult']:g} x average",
        lambda p: f"Exit on a close below VWAP or after 12 h. Stop {p['k']:g} x {ATR} below the signal close",
        ["zarattini2023vwap"]),
    "VWAP deviation reversion": (
        "Range days; loses on trend days",
        lambda p: f"{tfs(p['tf'])} close more than {p['z']:g} standard deviations below the day's VWAP (after 02:00 UTC)",
        lambda p: f"Exit when price is back at VWAP or after 6 h. Stop 3 x {ATR} below the signal close",
        ["kitron2026"]),
    "Time-of-day window": (
        "Stable hour-of-day seasonality (not found to persist)",
        lambda p: f"Buy every day at {p['hour']:02d}:00 UTC",
        lambda p: f"Sell after {p['hold_h']} h. No stop",
        ["padysak2022", "vojtko2023", "baur2019"]),
    "Intraday time-series momentum": (
        "Days that trend from open to close",
        lambda p: f"At {hm(p['t_dec'])} UTC, buy if the return since 00:00 UTC is above {p['thr'] * 100:g}%",
        lambda p: f"Sell after {p['hold']} minutes. No stop",
        ["shen2022", "wen2022", "gao2018"]),
    "Session opening-range breakout": (
        "Session opens with directional follow-through",
        lambda p: (f"5 min close above the high of the {p['rng']}-minute range that starts at {hm(p['start'])} UTC, every calendar day"
                   + (" (the U.S. stock open in summer time; one hour before it in winter)" if p["start"] == 810 else "")),
        lambda p: f"Stop at the range {'low' if p['stop_mode'] == 'low' else 'midpoint'}. Exit 8 h after the range starts",
        ["zarattini2023orb", "wu2026"]),
    "Previous-day-high breakout": (
        "Trend days that clear the prior day's high",
        lambda p: f"First {tfs(p['tf'])} close above the previous UTC day's high",
        lambda p: f"Stop {p['k']:g} x {ATR} below the signal close. Exit at 23:59 UTC; one trade a day",
        ["practitioner"]),
    "Pivot S1 bounce": (
        "Range days that hold the first support level",
        lambda p: f"{tfs(p['tf'])} bar trades down to the classic pivot S1 and closes back above it",
        lambda p: f"Target: pivot point P. Stop {p['k']:g} x {ATR} below S1. Exit at 23:59 UTC",
        ["practitioner"]),
    "Weekend dislocation reversion": (
        "Weekends, when the gold market is shut and PAXG drifts from its Friday level",
        lambda p: f"Between Friday 22:00 and Sunday 21:00 UTC, PAXG closes {p['x'] * 100:g}% below its Friday 22:00 UTC price (5 min bars)",
        lambda p: ("Target: " + ("the Friday 22:00 price" if p["tgt_frac"] == 1.0 else f"{int(p['tgt_frac'] * 100)}% of the way back to the Friday price")
                   + f". Stop {2 * p['x'] * 100:g}% below the signal close. Forced exit Monday 00:00 UTC"),
        ["jung2026", "harvey2025", "castello2026"]),
    "Gold-leads-PAXG catch-up": (
        "Gold market open and moving fast; PAXG quote lagging",
        lambda p: f"Gold reference (Binance XAUUSDT perpetual, signal only) rises more than {p['k']:g} standard deviations in {p['n']} min while PAXG has moved less than half as much",
        lambda p: f"Sell after {p['hold']} minutes. No stop",
        ["jung2026", "harvey2025"]),
    "PAXG-vs-gold premium reversion": (
        "PAXG temporarily cheap against gold while gold trades",
        lambda p: f"PAXG's premium to the gold reference falls more than {p['z0']:g} standard deviations below its {p['win'] // 60}-hour average",
        lambda p: "Exit when the premium is back at its average or after 12 h. Stop 1% below the signal close",
        ["jaiswal2026", "harvey2025"]),
}

A5 = "ATR(14) of 5 min bars"

STOCKS = {
    "5-min opening-range breakout, stocks in play": (
        "Stocks with unusually heavy opening volume (news, earnings)",
        lambda p: f"First 5-minute candle closes above its open and opening volume is at least {p['rv_min']:g} x its 14-day average; buy at 09:35 ET",
        lambda p: ("Stop at the low of the first candle" if p["stop_mode"] == "low" else "Stop 10% of the daily ATR below the first candle's close") + ". Exit at 15:58 ET",
        ["zarattini2024sip", "zarattini2023orb"]),
    "15/30-min opening-range breakout": (
        "Trend days after a clear opening range",
        lambda p: f"5 min close above the high of the first {p['rng']} minutes, before 12:00 ET",
        lambda p: f"Stop at the range {'low' if p['stop_mode'] == 'low' else 'midpoint'}" + (f"; target {p['tgt']:g} x risk above the range high" if p["tgt"] else "") + ". Exit at 15:58 ET",
        ["zarattini2023orb", "crabel1990"]),
    "Gap-and-go": (
        "Stock gaps up on news in a rising market; loses on market down days",
        lambda p: f"Opening gap up of at least {p['g'] * 100:g}% and a green first 5-minute candle; buy at 09:35 ET",
        lambda p: "Stop at the low of the first candle. Exit at 15:58 ET",
        ["zarattini2024sip", "practitioner"]),
    "Gap-down reversal (gap fill)": (
        "Overreaction gaps without bad fundamental news",
        lambda p: f"Opening gap down of at least {p['g'] * 100:g}% and price above the open after {p['wait']} minutes",
        lambda p: f"Target: the previous close (gap filled). Stop at the low of the first {p['wait']} minutes. Exit at 15:58 ET",
        ["berkman2012", "practitioner"]),
    "Previous-day-high breakout": (
        "Trend days that clear the prior day's high",
        lambda p: "Stock opens below yesterday's high and a 5 min bar closes above it before 14:05 ET",
        lambda p: f"Stop {p['k']:g} x {A5} below the signal close. Exit at 15:58 ET",
        ["practitioner"]),
    "NR7 day + opening-range breakout": (
        "Expansion after the narrowest daily range in a week",
        lambda p: f"Yesterday had the narrowest range of 7 days; 5 min close above the first {p['rng']}-minute high before 12:00 ET",
        lambda p: "Stop at the opening-range low. Exit at 15:58 ET",
        ["crabel1990"]),
    "High-of-day breakout with volume": (
        "Intraday trend continuation on rising volume",
        lambda p: f"After {'10:35' if p['start_k'] == 12 else '11:35'} ET, 5 min close at a new high of day on volume above {p['volmult']:g} x the day's average bar",
        lambda p: f"Stop 1.5 x {A5} below the signal close. Exit at 15:58 ET",
        ["practitioner"]),
    "Midday consolidation breakout": (
        "Afternoon trend resumption after a quiet lunch range",
        lambda p: "5 min close above the 11:30-13:30 ET range high, between 13:30 and 15:05 ET",
        lambda p: f"Stop at the range {'low' if p['stop_mode'] == 'low' else 'midpoint'}. Exit at 15:58 ET",
        ["practitioner"]),
    "Power-hour breakout": (
        "Strong closes on trend days",
        lambda p: "New high of day on a 5 min close between 15:05 and 15:45 ET",
        lambda p: f"Stop {p['k']:g} x {A5} below the signal close. Exit at 15:58 ET",
        ["gao2018", "practitioner"]),
    "Red-to-green reclaim": (
        "Weak open that is bought back",
        lambda p: f"Stock opens below yesterday's close and a 5 min bar closes back above it by {'10:05' if p['max_k'] == 6 else '11:05'} ET",
        lambda p: "Stop at the low of the day so far. Exit at 15:58 ET",
        ["practitioner"]),
    "1-minute volume-spike momentum": (
        "News bursts with immediate continuation",
        lambda p: f"1 min bar with volume above {p['mult']:g} x the 20-bar average, body above 5% of the daily ATR, close in the top quarter of the bar",
        lambda p: f"Time exit after {p['hold']} minutes. Stop at the low of the signal bar",
        ["practitioner"]),
    "VWAP trend following": (
        "Trend days that stay above VWAP",
        lambda p: f"First 5 min close above the session VWAP from {'09:35' if p['start_k'] == 0 else '10:00'} ET" + (" (only if the first candle was green)" if p["need_green"] else ""),
        lambda p: "Exit on a 5 min close below VWAP, or at 15:58 ET. No other stop",
        ["zarattini2023vwap"]),
    "Noise-area intraday momentum": (
        "Days that break out of their usual intraday range",
        lambda p: f"At each half hour, price is above max(open, previous close) x (1 + {p['mult']:g} x the 14-day average move from the open to that time of day)",
        lambda p: "Exit on a 5 min close below the higher of that boundary and VWAP, or at 15:58 ET",
        ["zarattini2024spy", "gao2018"]),
    "First-30-minute momentum": (
        "Strong opens that keep going",
        lambda p: f"At 10:00 ET the stock is up at least {p['k']:g} x daily ATR from its open",
        lambda p: f"Stop 0.5 x daily ATR below the signal close. Exit at {'12:00' if p['exit_k'] == 30 else '15:58'} ET",
        ["gao2018", "baltussen2021"]),
    "Late-day momentum (last 30 min)": (
        "Trend days with institutional buying into the close",
        lambda p: f"At 15:30 ET the first half hour was up and the day's gain is above {p['thr']:g} x daily ATR",
        lambda p: "Exit at 15:58 ET. No stop",
        ["gao2018", "baltussen2021"]),
    "Relative strength vs SPY": (
        "Stock leading a rising market",
        lambda p: f"At 10:30 ET the stock's gain from the open beats SPY's by at least {p['x']:g} x daily ATR and SPY is above its VWAP",
        lambda p: "Stop 0.5 x daily ATR below the signal close. Exit at 15:58 ET",
        ["practitioner"]),
    "EMA 9/20 cross above VWAP": (
        "Intraday trend starts; whipsaws in ranges",
        lambda p: "EMA(9) crosses above EMA(20) on 5 min bars with price above VWAP",
        lambda p: f"Exit when EMA(9) is below EMA(20), or at 15:58 ET. Stop {p['k']:g} x {A5} below the signal close",
        ["practitioner"]),
    "Supertrend flip above VWAP": (
        "Persistent intraday trends",
        lambda p: f"Supertrend(10, {p['mult']:g}) on 5 min bars flips up with price above VWAP",
        lambda p: "Exit when Supertrend flips down, or at 15:58 ET",
        ["practitioner"]),
    "First pullback to VWAP in uptrend": (
        "Up days with rising VWAP; loses when the market rolls over",
        lambda p: "Price above the open and VWAP rising; a 5 min bar touches VWAP and closes green above it (10:00-14:35 ET)",
        lambda p: f"Stop {p['k']:g} x daily ATR below VWAP. Exit at 15:58 ET",
        ["zarattini2023vwap", "practitioner"]),
    "VWAP deviation reversion": (
        "Range days; loses on trend-down days",
        lambda p: f"5 min close more than {p['z']:g} x {A5} below VWAP",
        lambda p: f"Exit when price is back at VWAP, or at 15:58 ET. Stop 2 x {A5} below the signal close",
        ["heston2010", "practitioner"]),
    "RSI(2) pullback above VWAP": (
        "Brief dips inside an intraday uptrend",
        lambda p: f"RSI(2) on 5 min bars below {p['thr']} while price is above VWAP and the 50-bar average",
        lambda p: f"Exit on a close above the 5-bar average, or at 15:58 ET. Stop 2.5 x {A5} below the signal close",
        ["connors2008"]),
    "Bollinger lower-band reversion": (
        "Range days",
        lambda p: f"5 min close below the lower Bollinger band (20, {p['k']:g}) with RSI(14) below 30",
        lambda p: f"Exit when price is back at the 20-bar average, or at 15:58 ET. Stop 2.5 x {A5} below the signal close",
        ["bollinger2001"]),
    "Opening-drive fade": (
        "Panic opens that reverse",
        lambda p: f"At 09:45 ET the stock is down at least {p['k']:g} x daily ATR from its open",
        lambda p: f"Exit when price is back at VWAP or after {p['hold']} minutes. Stop 0.5 x daily ATR below the signal close",
        ["berkman2012", "practitioner"]),
    "Turnaround after a big down day": (
        "Oversold bounces in a rising market",
        lambda p: f"Yesterday's fall was at least {p['k']:g} x daily ATR and today's first 5-minute candle is green; buy at 09:35 ET",
        lambda p: "Stop at the low of the first candle. Exit at 15:58 ET",
        ["practitioner"]),
}

# Ideas that could not be tested with the data available here. Metrics are left blank on purpose.
NEEDS_TESTING = {
    "PAXG": [
        ("Passive spread capture (resting limit orders on both sides, long inventory only)", "seconds-minutes", "Quiet, range-bound hours",
         "Post a bid at or inside the best bid; needs order-book depth and queue-position data", "Sell at the offer; pull bids when gold moves", ["rosch2026"]),
        ("Order-book imbalance scalp", "seconds", "Liquid hours with visible depth", "Buy when bid depth outweighs ask depth by a set ratio", "Exit after N seconds or on imbalance flip", ["albers2021", "bieganowski2026"]),
        ("Macro-release breakout (CPI, payrolls, Fed days)", "1-5 min", "Scheduled news with large gold moves", "Buy a break of the pre-release range high", "Stop at the range low; exit within 30-60 min", ["practitioner"]),
        ("London fixing window drift (10:30 and 15:00 London)", "5 min", "Minutes around the LBMA auctions", "Buy before the auction if gold drifted up into it", "Exit after the auction", ["caminschi2014"]),
        ("Multi-level grid or averaging-down ladder", "minutes-hours", "Range-bound gold market",
         "Several resting bids on a price grid below the market, adding to the position as price falls; the bids together never exceed the cash", "Resting offers one grid step above each fill; stop below the grid", ["practitioner"]),
        ("Cross-exchange PAXG price gap", "1 min", "PAXG cheaper on Binance than on another venue", "Buy when the Binance price is below the other venue by more than costs", "Exit on convergence; time stop", ["jaiswal2026"]),
    ],
    "BTC": [
        ("Order-book imbalance / microprice scalp", "seconds", "Liquid hours", "Buy when bid depth outweighs ask depth", "Exit after N seconds or on imbalance flip", ["albers2021", "bieganowski2026"]),
        ("Multi-level grid or averaging-down ladder with maker-only orders on a zero-maker-fee pair", "minutes-hours", "Range-bound market",
         "Several resting bids on a price grid below the market, adding to the position as price falls; the bids together never exceed the cash", "Resting offers one grid step above each fill; stop below the grid", ["f_binance_promo"]),
        ("Funding-rate and futures-basis signal traded on spot", "1-8 h", "Extreme negative funding (crowded shorts)", "Buy spot when perpetual funding is deeply negative", "Exit at the next funding time; stop 2 x ATR", ["practitioner"]),
        ("Liquidation-cascade rebound", "1-5 min", "Forced-selling spikes", "Buy after a liquidation burst above a size threshold", "Exit on a partial retrace; hard stop", ["practitioner"]),
        ("Cross-exchange lead-lag (U.S. venue premium)", "seconds-minutes", "U.S. hours", "Buy on Binance when the U.S. venue price leads upward", "Exit after N minutes", ["albers2021"]),
    ],
    "STOCKS": [
        ("Opening-range breakout on the full 'stocks in play' universe (all Shariah-compliant U.S. stocks ranked by opening relative volume)", "5 min",
         "Daily catalysts across thousands of names", "Top relative-volume names each day; buy only when the first 5-minute candle is green", "Stop 10% of ATR; exit at the close", ["zarattini2024sip"]),
        ("Pre-market catalyst and earnings-gap plays", "1-5 min", "Earnings and news days", "Pre-market high break after the open", "Stop at the pre-market VWAP", ["practitioner"]),
        ("Level-2 / tape-reading scalps", "seconds", "Liquid large caps", "Bid stacking and large prints at the offer", "Exit within seconds to minutes; one round trip per slot per day in a cash account", ["practitioner"]),
        ("Closing-auction imbalance momentum", "last 10 min", "Large published buy imbalances", "Buy when the exchange publishes a large buy imbalance", "Sell in the closing auction", ["practitioner"]),
        ("News-sentiment momentum", "1-15 min", "Fresh company news", "Buy on a positive headline score with a volume spike", "Time exit; stop at the pre-news price", ["practitioner"]),
    ],
}
