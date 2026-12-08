"""Data-snooping check on the out-of-sample daily series (White's reality check, stationary bootstrap).

  python reality_check.py CACHE_CRYPTO CACHE_STOCKS OUT_JSON

Picking the best of ~24 strategies after seeing their out-of-sample results flatters the winner.
For each market this asks two questions of the whole set of out-of-sample daily net-return series:
  1. Reality-check p-value: how often would the best strategy look at least this good if none of
     them had a positive true mean?
  2. Simultaneous 95% upper bound: the highest true mean daily return that is still compatible
     with the data for ANY of the strategies (studentised max statistic, so the bound holds
     after picking the winner).
"""
import json
import sys

import numpy as np

B, BLOCK, SEED = 200000, 10, 7


def stationary_indices(n, rng):
    """Politis-Romano stationary bootstrap: blocks of geometric length with mean BLOCK days."""
    start = rng.integers(0, n, size=n)
    new = rng.random(n) < 1.0 / BLOCK
    new[0] = True
    first = np.maximum.accumulate(np.where(new, np.arange(n), 0))  # where the block that covers day t began
    return (start[first] + np.arange(n) - first) % n


def check(series):
    names = sorted(series)
    X = np.column_stack([series[k] for k in names])
    n = len(X)
    mean = X.mean(0)
    rng = np.random.default_rng(SEED)
    dev = np.empty((B, X.shape[1]))
    for b in range(B):
        dev[b] = X[stationary_indices(n, rng)].mean(0) - mean
    best = int(mean.argmax())
    p_rc = float((dev.max(1) >= mean[best]).mean())            # H0: no strategy has a positive mean
    se = np.maximum(dev.std(0, ddof=1), 1e-12)
    crit = float(np.percentile((-dev / se).max(1), 95))        # studentised, simultaneous over all strategies
    upper = mean + crit * se
    top = int(upper.argmax())
    # The block bootstrap can understate the error when daily returns are negatively autocorrelated
    # or the sample is short. The same bound with the plain standard error (sd / sqrt(days)) is
    # reported next to it; the report quotes both and reads the wider one.
    se_plain = np.maximum(X.std(0, ddof=1) / np.sqrt(n), 1e-12)
    crit_plain = float(np.percentile((-dev / se_plain).max(1), 95))
    upper_plain = mean + crit_plain * se_plain
    top_plain = int(upper_plain.argmax())
    return dict(days=int(n), strategies=len(names), best=names[best], best_mean=float(mean[best]), best_se=float(se[best]),
                best_se_plain=float(se_plain[best]), reality_check_p=p_rc, simultaneous_critical_value=crit,
                upper_bound_any_strategy=float(upper[top]), upper_bound_strategy=names[top],
                plain_se=dict(simultaneous_critical_value=crit_plain, upper_bound_any_strategy=float(upper_plain[top_plain]),
                              upper_bound_strategy=names[top_plain]),
                per_strategy={k: dict(mean=float(mean[i]), se=float(se[i]), se_plain=float(se_plain[i]),
                                      upper95_simultaneous=float(upper[i]), upper95_simultaneous_plain_se=float(upper_plain[i]))
                              for i, k in enumerate(names)})


def load(cache, tag, results_json):
    names = [r["name"] for r in json.load(open(results_json))["results"]]
    return {n: np.load(f"{cache}/daily_{tag}_{n.replace('/', '-').replace(' ', '_')}.npy") for n in names}


if __name__ == "__main__":
    ccache, scache, outp = sys.argv[1:4]
    res = {}
    for market, cache, tag, rj in (("PAXG", ccache, "PAXG", "results/paxg.json"), ("BTC", ccache, "BTC", "results/btc.json"),
                                   ("STOCKS", scache, "STK", "results/stocks.json")):
        r = check(load(cache, tag, rj))
        res[market] = r
        print("%-6s %d strategies, %d days: best '%s' %+.4f%%/d (se %.4f bootstrap, %.4f plain); reality-check p = %.3f; "
              "simultaneous 95%% upper bound for any strategy %+.4f%%/d (%s); with plain standard errors %+.4f%%/d (%s)" % (
                  market, r["strategies"], r["days"], r["best"], r["best_mean"] * 100, r["best_se"] * 100, r["best_se_plain"] * 100,
                  r["reality_check_p"], r["upper_bound_any_strategy"] * 100, r["upper_bound_strategy"],
                  r["plain_se"]["upper_bound_any_strategy"] * 100, r["plain_se"]["upper_bound_strategy"]))
    json.dump(dict(bootstrap=dict(replications=B, mean_block_days=BLOCK, seed=SEED), **res), open(outp, "w"), indent=1)
    print("saved", outp)
