"""The forward test, on paper only: `python3 live.py` updates the data, names today's market phase, writes what every rule holds into paper/ledger.csv BEFORE the result is known, and scores the ledger. It places no orders.
Rules followed: council (../brain), sma50 (Bitcoin above its 50-day average), up_phases (Bitcoin in the three rising phases), allweather (the system that failed its exam; kept for comparison), hold. All pay 0.20% per side."""
import sys, json, shutil, subprocess, urllib.request, pandas as pd, lib
from commanders import allweather
L = lib.HERE / "paper" / "ledger.csv"; BRAIN = lib.HERE.parent / "brain"; RULES = ["council", "sma50", "up_phases", "allweather", "hold"]; UP = ("hot_up", "calm_up", "recovery")
API = "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=5m&limit=1000&startTime={}"


def klines(start):
    out = []; t = int(pd.Timestamp(start).timestamp() * 1000)
    while True:
        k = json.loads(urllib.request.urlopen(API.format(t), timeout=60).read()); out += k
        if len(k) < 1000: break
        t = k[-1][0] + 1
    x = pd.DataFrame([r[:5] for r in out], columns=["t", *"ohlc"]).astype(float); x.index = pd.to_datetime(x.pop("t"), unit="ms"); return x


def score():
    """50,000 dollars per rule. A line is traded at the first 5-minute open after it was written, only when the target changed."""
    g = pd.read_csv(L, parse_dates=["written_utc"]); k = klines(g["written_utc"].iloc[0].floor("5min")); p = k["c"].iloc[-1]; out = {}
    for n in RULES:
        cash, q, cur = 50000., 0., 0.
        for _, r in g.iterrows():
            f = k[k.index > r["written_utc"]]
            if f.empty or abs(r[n] - cur) < 1e-9: continue
            o = f["o"].iloc[0]; d = r[n] * (cash + q * o) - q * o; d = min(d, cash / (1 + lib.BRIEF)); cash -= d + abs(d) * lib.BRIEF; q += d / o; cur = r[n]
        out[n] = round(cash + q * p)
    print(f"PAPER, {len(g)} lines since {g['written_utc'].iloc[0]:%Y-%m-%d %H:%M} UTC, 50,000 dollars each:", out)


if __name__ == "__main__":
    if "--score" in sys.argv: score(); raise SystemExit
    subprocess.run([sys.executable, "live.py"], cwd=BRAIN, check=True)
    for n in ("5m", "chain"): shutil.copy(lib.RAW / "brain" / f"live_{n}.parquet", lib.RAW / "_locked" / f"live_{n}.parquet")
    D = lib.Data("live"); b = D.bars(); end = b.index[-1] + lib.FIVE; P = lib.phase5(D).iloc[-1]; c = pd.read_csv(BRAIN / "paper" / "ledger.csv").iloc[-1]; assert str(c["bar_close_utc"]) == str(end), (c["bar_close_utc"], end)
    line = dict(written_utc=pd.Timestamp.now("UTC").tz_localize(None).floor("s"), bar_close_utc=end, price=round(b["c"].iloc[-1], 2), phase=P, council=c["council"], sma50=lib.sma50_w(D).iloc[-1], up_phases=float(P in UP), allweather=round(float(allweather.weights(D).iloc[-1]), 4), hold=1.)
    day = D.bars("1D")["c"]; print(f"\nBitcoin {line['price']:,.0f} at {end} UTC | phase: {P} | 50-day average {day.rolling(50).mean().iloc[-1]:,.0f}\nholds:", {n: float(line[n]) for n in RULES}); L.parent.mkdir(exist_ok=True); old = pd.read_csv(L) if L.exists() else None
    if old is None or str(old["bar_close_utc"].iloc[-1]) != str(end): pd.DataFrame([line]).to_csv(L, mode="a", header=old is None, index=False)
    score()
