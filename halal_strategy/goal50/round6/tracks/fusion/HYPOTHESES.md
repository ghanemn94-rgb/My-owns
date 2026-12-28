# Track fusion: written before any return was computed by this track
What I already knew: the reports of the four family researchers (design window 2020-07..2023-12), so signs and the choice of gauges for the market gate are NOT blind.
The model itself is blind: it only learns from days before each refit. Therefore the walk-forward comparison (section A) is the honest part, the gate (section C) is not.

## Inputs (every one ranked per day among the training universe, missing = middle rank 0, no missing flags; windows look back only)
PRICE  returns 1 3 7 14 30 60 120, distance to 28/60/365-day high, return/vol 30, vol 30, vol 7/30, idiosyncratic vol, max day 7 and 30, skew, range 7, close location 7, volume 7/30 and 30/90, size, Amihud, trades 7/90, trade size 7/30, taker share 7 and 30, beta, correlation, downside beta, residual return 7 and 30, age
HOUR   the 14 inputs of the older hour-by-hour model (concentration, biggest hour, gap to the day's average price, dollar-pair minus bitcoin-pair taker share, last six hours, US and Asia session, jump share, hourly autocorrelation, large-trade share)
POS    funding 7d (-), 30d (-), funding 7d minus own 30d (-), premium 7d (-), futures/spot volume against own 90 days (-), its level (-), open-interest growth 7d (-), open interest/spot volume (-), small accounts long (-), its change (-), top traders minus small accounts (+), spot minus futures taker share (+), young contract (-)
FUND   growth of fees, revenue, DEX volume, tvl, applications' fees minus price (+), stablecoins, addresses, transactions (+); per dollar of market cap: fees, revenue, tvl, DEX volume, addresses (+); mvrv (-); supply growth 90d (-); the two composites
EVENT  recency (exp(-days/14), never = 0) of upgrade date passed (-), airdrop notice (-), swap (-), margin/loan removal (-), risk label (-), new pair (0), margin/futures added (0), earn product (-), promo (-); articles 7d, 30d (attention, -); upgrade ahead 2-14 days (+)
CB     Coinbase share 7-30 (+), 30-90 (+), level (+), premium against BTC 7d and 30d (+), Coinbase flow (+), first 30 days after listing (-)
CROSS  written interactions nobody could see alone (sum of ranks unless said):
  X1 use of the network grows + funding low + price calm (small |30-day return|)   (+)  buyers of the thing itself, no speculators yet
  X2 Coinbase share rises + open interest does not + price calm                    (+)  cash gathering
  X3 7-day rise that is spot-led: return rank x (low futures heat + high taker share) (+)
  X4 fresh exchange news x 7-day rise                                              (-)  good news is sold
  X5 cheap business (V) + trend (30-day return)                                    (+)
  X6 crowding (funding+premium+heat+open interest) x trades surge                  (-)  the crowd everywhere
## Horizon: 7 days (primary)
Reasons: nearly all inputs are 7-30 day windows, so they change over about a week; at 1-3 days a 0.30% round trip eats the forecast; at 28 days three and a half years hold only 45 independent labels. 3, 14 and 28 are reported. Label = rank of the return open t+1 -> open t+1+h inside the day; a coin that stops trading gets 90% of its last close (as the simulator does), so dead coins stay in the training.
## A. Coin model, refit every quarter from 2020-07-01, training rows only if the label ended before the refit day; ridge and LightGBM, each strongly regularised, several seeds; final = mean of the two daily ranks
A1 price-only (PRICE+HOUR) has a positive 7-day rank correlation (reversal, low volatility, attention).
A2 information-only (POS+FUND+EVENT+CB) positive but smaller.
A3 everything > price-only by a small margin (+0.5 to +1 point of IC). If the paired difference has |t|<2 I will say it adds nothing.
A4 leaving out CB or POS costs most, leaving out FUND or EVENT costs nothing.
A5 LightGBM (interactions) does not beat ridge clearly; the written crosses add little.
Placebos: labels shifted by 60+ days before training; "has the value" as score.
## B. Market model: ridge on about 15 market gauges -> next 7/14/28-day return of the equal-weight basket, refit quarterly. I expect it to be no better than bitcoin > 50-day mean (too few independent weeks). 
## C. Gate by votes of the families (known from the reports, so in-sample): trend BTC>50d; breadth of coins above own 50d mean; buyers (taker share 30>180); business breadth >half; washed-out market (negative funding) as entry in a falling market; small accounts leaning in and many exchange articles as brakes.
 Expected: the mean of several votes has the same return as the best single one, a smaller drawdown and a wider plateau. I will test a small number of forms and report all.
## D. Book: top k by score, hold until the coin leaves the top keep*k, k about 10-15; gate daily; cash otherwise.

## Added after section A (rank label: IC 13-14 at 7 days for price alone, nothing added by the information, and NO money: best fifth +0.2% a week, t 0.5)
The rank label teaches "calm coins fall less often" (median), while a long-only book lives from the mean. Two other labels, reasons written before looking:
 L2 mean label: 7-day return minus the day's average, clipped to -30%..+60%.   L3 skill label: rank of (return - beta x average return) / volatility: removes the calm-coin effect.
 L4 = L2 but trained only on days when bitcoin is above its 50-day mean, because only then money is at work.
Judged by the mean of the best fifth minus all on gate-open days and by percentile against random books, not by IC.

## Added after the label test (mean label L2: best fifth +0.6..0.7% a week, t about 3, from price alone; the information adds nothing; fades to zero in 2023)
STATE crosses: a per-day rank times a market state in -1..1 (the four researchers looked at either the coins or the market, never at which coins win in which market). Signs written first:
 S1 size x (coins lag bitcoin)    (+) when the average coin loses against bitcoin the big coins win; when it leads, small ones do. State = -clip(log(average coin / bitcoin) against its 50-day mean / 0.2)
 S2 beta x trend                  (+) high beta in an uptrend, low beta in a downtrend. State = clip(log(BTC / 50-day mean) / 0.1)
 S3 30-day return x trend         (+) winners go on in an uptrend, reverse in a downtrend
 S4 low funding x washed-out      (+) the most shorted coins bounce most when everybody is short. State = 7-day mean share of coins with negative funding
 S5 Coinbase share 7-30 x trend   (+) new dollars matter when the tide comes in
B. MARKET MODEL gauges (written sign = the family's): trend50 +, trend200 +, breadth +, average coin 30d +, negative funding share +(in downtrend), funding 7d -, small accounts 7-30 -, buyers 30-180 +, USDT 7-90 +, business breadth +, articles -, stablecoins 30d +, fear/greed -, mvrv -. Ridge, refit quarterly, 14-day label (7 and 28 as check), only past data.

## Added after sections B, C and the comparison under the same gate
Seen: the learned market model fails (forecast and outcome negatively correlated in 2021 and 2022), so the gate is made of fixed votes. Model with everything = model with price only (top fifth +0.87 against +0.88% a week).
D2 TWO MODELS instead of one: average of the daily rank of the price model and of the information model. Reason: the price inputs have three more years of history, so a joint fit gives the information almost no weight; the price model fades in 2022-23 and the information model does the reverse. Expected: smoother over the years, not higher in total.
