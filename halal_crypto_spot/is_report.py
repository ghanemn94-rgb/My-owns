"""In-sample scorecard of the frozen candidates (2017-2020 only)."""
from research_lib import *
from strategies import FINAL
if __name__ == "__main__":
    print(HDR); run("BTC buy&hold", one(C.BTC > 0)); run("BTC > SMA50", one(C.BTC > C.BTC.rolling(50).mean()))
    for n, f in FINAL.items():
        R, _ = run(n, f(D)); run("   2x cost", f(D), cost=.003)
        top = R.pnl.drop("BTC").sort_values(ascending=False).index[:3]; run("   ex-top3 " + ",".join(top), f(D, exclude=tuple(top)) if n[:2] != "S3" else f(D, tilt=0.))
