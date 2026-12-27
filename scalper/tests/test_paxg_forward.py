"""PAXG forward test: possible fills only, no look-ahead, frozen numbers. No network."""
import hashlib, pathlib, unittest
import numpy as np
from scalper.paxg import forward as fw, backtest as bt
from scalper.paxg.core import Account, CENTRAL

ROOT = pathlib.Path(__file__).resolve().parents[2]


def market(days=8, seed=1, jump=None):
    """random gold, a coin that follows it, and an optional minute (index) in which the coin is 3 % dear"""
    r = np.random.default_rng(seed); n = days * 1440; t = int(np.datetime64("2026-03-02", "ms").astype(np.int64)) + np.arange(n) * bt.MIN
    x = 4000 * np.exp(np.cumsum(r.normal(0, 2e-4, n))); c = x * np.exp(r.normal(0, 3e-4, n))
    if jump: c[jump:jump + 30] *= 1.03
    o = np.r_[c[0], c[:-1]]; h, l = np.maximum(o, c) * 1.0001, np.minimum(o, c) * .9999; q = np.full(n, 5e4); k = np.ones(n)
    return np.c_[t, o, h, l, c, q, q, k, q / 2], np.c_[t, x, x, x, x, q, q, k, q / 2]


class Forward(unittest.TestCase):
    def test_fills_only_at_traded_prices(s):
        """the frozen engine buys at 4100 in a minute that traded 3990 to 4000; Real must not"""
        a, b = Account(usd=1e4), fw.Real(usd=1e4)
        for z in (a, b): z.minute(0, 4000., 3990., 1e6, 0., 4100., .01, 3995.)
        s.assertEqual(a.fills[0][2], 4100.); s.assertEqual(b.fills[0][2], 4000.)
        b = fw.Real(oz=1.); b.minute(0, 4000., 3990., 1e6, 1e6, 3900., .01, 3995.); s.assertEqual(b.fills[0][2], 3990.)

    def test_every_fill_inside_its_minute(s):
        c, x = market(jump=6000); g = fw.grid(c, x); hi = dict(zip(g["t"].tolist(), g["h"])); lo = dict(zip(g["t"].tolist(), g["l"]))
        for r in fw.test(g, "2026-03-06").values():
            for t, _, p, _ in r["fills"]: s.assertTrue(lo[t] - 1e-9 <= p <= hi[t] + 1e-9)

    def test_dear_coin_is_sold_and_bought_back(s):
        c, x = market(jump=6000); r = fw.test(fw.grid(c, x), "2026-03-06")["200/0", "normal"]
        s.assertEqual({f[1] for f in r["fills"]}, {"SELL", "BUY"}); s.assertGreater(fw.numbers(r)["extra"], 0)

    def test_no_look_ahead(s):
        c, x = market(jump=6000); a = fw.test(fw.grid(c, x), "2026-03-06"); n = 7 * 1440; b = fw.test(fw.grid(c[:n], x[:n]), "2026-03-06")
        for k in b: np.testing.assert_array_equal(b[k]["r"], a[k]["r"][:len(b[k]["r"])])

    def test_engine_is_put_back(s):
        fw.test(fw.grid(*market()), "2026-03-06"); s.assertIs(bt.Account, Account)

    def test_no_trades_equals_holding(s):
        n = fw.numbers(fw.test(fw.grid(*market()), "2026-03-06")["200/0", "normal"]); s.assertEqual((n["fills"], n["t_extra"]), (0, 0.)); s.assertAlmostEqual(n["mean"], n["hold"])

    def test_verdict(s):
        z = dict(days=182, mean=.31, t_mean=2.1, extra=.2, t_extra=2.5)
        s.assertIn("وصلت 0.3%", fw.verdict(z)); s.assertIn("ولم تصل", fw.verdict({**z, "mean": .29})); s.assertEqual(fw.verdict({**z, "mean": .1, "t_extra": 1.9}), "لم تنجح"); s.assertIn("مبكر", fw.verdict({**z, "days": 181}))
        x = dict(r=np.arange(300) * 1e-6, hold=np.zeros(300), fills=[]); s.assertEqual(fw.numbers(x, fw.JUDGE)["days"], 182)

    def test_rules_are_the_frozen_ones(s):
        for l in (ROOT / "scalper/research/freeze/HASHES10.txt").read_text().splitlines(): h, f = l.split(); s.assertEqual(hashlib.sha256((ROOT / f).read_bytes()).hexdigest(), h, f)


if __name__ == "__main__": unittest.main()
