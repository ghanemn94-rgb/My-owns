"""PAXG far sell order on Kraken: fills, hedge, no look-ahead, verdict, frozen rule. No network."""
import datetime as dt, hashlib, pathlib, unittest
import numpy as np
from scalper.paxg import kraken as kr
from scalper.research.freeze import rule11 as rule

ROOT = pathlib.Path(__file__).resolve().parents[2]
A = dt.date(2026, 3, 2); T0 = kr.sec(A)


def market(days=2, sweeps=((40000., 1.04, 2.),), paxg=4000., eth=2000., crash=None):
    """PAXG/USD and ETH/USD print every 5 s on both sides, PAXG/ETH prints fair every minute; a sweep = (second, price as multiple of fair, ounces). crash = (second, factor) for ETH"""
    n = days * 17280; t = T0 + np.arange(n) * 5.; ones = np.ones(n); e = np.full(n, eth)
    if crash: e[t >= T0 + crash[0]] *= crash[1]
    two = lambda p, q: np.concatenate([np.c_[t, p * 1.0001, q * ones, ones, ones], np.c_[t + .5, p * .9999, q * ones, -ones, ones]])
    f = T0 + np.arange(days * 1440) * 60. + 7; X = np.c_[f, np.full(len(f), paxg / eth), np.full(len(f), .1), np.ones(len(f)), np.ones(len(f))]
    X = np.concatenate([X] + [[[T0 + s, paxg / eth * m, q, 1., 1.]] for s, m, q in sweeps]); I = lambda x: np.c_[x[np.argsort(x[:, 0], kind="stable")], np.arange(len(x))]
    return {"PAXGETH": I(X), "PAXGUSD": I(two(np.full(n, paxg), 1.)), "ETHUSD": I(two(e, 5.))}


def go(P, days=2, account=1000., case="careful", fees="flat"): return rule.run(P, T0, T0 + days * 86400, account, case, fees)


class Kraken(unittest.TestCase):
    def test_sweep_is_sold_and_bought_back(s):
        r = go(market()); s.assertEqual(len(r["fills"]), 1); f = r["fills"][0]
        s.assertAlmostEqual(f["usd"], 1000., delta=2); s.assertAlmostEqual(f["margin_bp"], 300.); s.assertTrue(80 < f["net_bp"] < 105)      # 3 % over fair less .4 + .8 + .8 % of fees
        s.assertAlmostEqual(r["extra_pct"].sum(), f["gain_usd"] / 10)

    def test_no_order_is_hit_below_our_price(s):
        s.assertEqual(go(market(sweeps=((40000., 1.0295, 2.),)))["fills"], [])

    def test_only_a_share_of_the_volume(s):
        f = go(market(sweeps=((40000., 1.04, .5),)))["fills"][0]; s.assertAlmostEqual(f["ounces"], .075)

    def test_falling_coin_is_a_loss(s):
        """ETH drops 5 % one second after our fill: the loss is booked, not hidden"""
        r = go(market(crash=(40001., .95))); s.assertLess(r["fills"][0]["net_bp"], -300); s.assertLess(r["extra_pct"].min(), -3)

    def test_unsold_coin_is_never_a_gain(s):
        P = market(); e = P["ETHUSD"]; P["ETHUSD"] = np.r_[e[e[:, 0] < T0 + 40000], np.c_[T0 + 40010., 2000 * .9999, .05, -1., 1., 1e9]]
        s.assertLess(go(P)["fills"][0]["net_bp"], go(market())["fills"][0]["net_bp"])

    def test_no_look_ahead(s):
        P = market(4, ((40000., 1.04, 2.), (150000., 1.05, 2.), (260000., 1.05, 2.))); a = go(P, 4); cut = T0 + 2 * 86400
        b = go({k: v[v[:, 0] < cut] for k, v in P.items()}, 2); s.assertEqual(len(a["fills"]), 3); np.testing.assert_array_equal(b["extra_pct"], a["extra_pct"][:2])

    def test_verdict(s):
        def made(days, mean, sd=0., worst=None, missing=()):
            v = mean + sd * np.random.default_rng(0).normal(size=days)
            if worst is not None: v[3] = worst
            r = dict(days=np.datetime64("2026-12-29") + np.arange(days), extra_pct=v, extra_usd=v * 10, fills=[], missing=list(missing), late=[]); return {("careful", "volume"): r, ("careful", "flat"): r}
        s.assertIn("مبكر", kr.verdict(made(100, .1))); s.assertEqual(kr.verdict(made(200, .1, .1)), "نجحت"); s.assertEqual(kr.verdict(made(200, -.1, .1)), "لم تنجح"); s.assertEqual(kr.verdict(made(200, .1, .1, -6.)), "لم تنجح")
        s.assertIn("غير واضحة", kr.verdict(made(200, .05, 1.))); s.assertEqual(kr.verdict(made(400, .02, 2.)), "لم تنجح"); s.assertIn("ناقصة", kr.verdict(made(200, .1, .1, missing=[1])))
        z = made(400, .1, .1)
        for r in z.values(): r["extra_pct"][182:] = -1.
        s.assertEqual(kr.verdict(z), "نجحت")                               # days after the verdict do not change it

    def test_rule_is_frozen(s):
        for line in (ROOT / "scalper/research/freeze/HASHES11.txt").read_text().splitlines():
            h, n = line.split(); s.assertEqual(hashlib.sha256((ROOT / "scalper/research/freeze" / n).read_bytes()).hexdigest(), h)
        for line in (ROOT / "scalper/research/freeze/HASHES12.txt").read_text().splitlines():
            h, n = line.split(); s.assertEqual(hashlib.sha256((ROOT / n).read_bytes()).hexdigest(), h)


if __name__ == "__main__": unittest.main()
