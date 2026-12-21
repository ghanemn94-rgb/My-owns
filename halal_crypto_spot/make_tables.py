"""Render results/oos/*.json into charts and markdown tables (no calculations beyond formatting)."""
import json, pathlib, numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
R = pathlib.Path(__file__).parent / "results" / "oos"; J = lambda n: json.load(open(R / f"{n}.json"))
c, pl = J("core"), J("plateau"); S = ["S3 Majors Core", "S1 Regime Rotator", "S2 Trend Leaders"]; B = ["BTC > SMA50", "BTC Buy & Hold"]
W = {"FULL": "2021–2026", "EXMANIA": "2022–2026", "RECENT": "2024–2026", **{str(y): str(y) for y in range(2021, 2027)}}
INK, MUT, GRID = "#191919", "#666666", "#e6e6e6"; COL = {"S3 Majors Core": "#257de0", "S1 Regime Rotator": "#f47230", "S2 Trend Leaders": "#00b894", "BTC > SMA50": "#191919", "BTC Buy & Hold": "#a3a3a3"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": MUT, "xtick.color": MUT, "ytick.color": MUT, "axes.edgecolor": GRID, "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False})

e = pd.read_csv(R / "equity.csv", index_col=0, parse_dates=True); fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
t = 50000 * 1.003 ** np.arange(len(e)); m = t < 1.05e6; ax.plot(e.index[m], t[m], color=MUT, lw=1.5, ls=(0, (6, 4)), zorder=1)
ax.annotate("0.30%/day target:\n$34M by Dec 2026", (e.index[m][-1], t[m][-1]), xytext=(8, -22), textcoords="offset points", color=MUT, fontsize=9)
for n in ["BTC Buy & Hold", "BTC > SMA50", "S2 Trend Leaders", "S1 Regime Rotator", "S3 Majors Core"]:
    ax.plot(e.index, e[n], color=COL[n], lw=2, solid_capstyle="round", solid_joinstyle="round", label=n, zorder=3)
ends = sorted(((e[n].iloc[-1], n) for n in e), reverse=True); ypos = []
for v, n in ends: y = np.log(v); y = min(y, ypos[-1] - .135) if ypos else y; ypos.append(y); ax.plot(e.index[-1], v, "o", ms=8, color=COL[n], mec="white", mew=2, zorder=4, clip_on=False); ax.annotate(f"{n}  ${v/1e3:,.0f}K", (e.index[-1], np.exp(y)), xytext=(10, 0), textcoords="offset points", va="center", fontsize=9)
ax.set_yscale("log"); ax.set_ylim(2.2e4, 1.1e6); ax.set_yticks([25e3, 50e3, 1e5, 2.5e5, 5e5, 1e6]); ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"${v/1e3:,.0f}K" if v < 1e6 else "$1M")); ax.minorticks_off(); ax.grid(axis="y", color=GRID, lw=1); ax.tick_params(length=0)
ax.set_title("Out of sample, no strategy came near 0.30% per day", loc="left", fontsize=13, fontweight="bold", pad=30); ax.text(0, 1.035, "$50,000 from 1 Jan 2021 to 20 Dec 2026, net of 0.15% per side, log scale", transform=ax.transAxes, color=MUT, fontsize=10)
fig.subplots_adjust(left=.07, right=.79, top=.86, bottom=.07); fig.savefig(R / "equity.png"); plt.close()

fig, axs = plt.subplots(1, 4, figsize=(11, 3.9), dpi=200, sharey=True); ys = [str(y) for y in range(2021, 2027)]
for ax, n in zip(axs, S + ["BTC > SMA50"]):
    v = [c[n]["base"][y]["daily_geo"] for y in ys]; ax.bar(range(6), v, width=.62, color=COL[n], zorder=3); ax.axhline(0, color=MUT, lw=1, zorder=2); ax.axhline(.3, color=MUT, lw=1.5, ls=(0, (6, 4)), zorder=2.5)
    for i, x in enumerate(v): ax.text(i, x + (.012 if x >= 0 else -.012), f"{x:.2f}", ha="center", va="bottom" if x >= 0 else "top", fontsize=8, bbox=dict(fc="white", ec="none", pad=.6), zorder=4)
    ax.set_xticks(range(6), ["’" + y[2:] for y in ys]); ax.set_title(n, fontsize=10, loc="left"); ax.grid(axis="y", color=GRID, lw=1, zorder=0); ax.tick_params(length=0); ax.set_ylim(-.26, .57)
axs[0].text(5.45, .312, "Target 0.30", fontsize=8, color=MUT, ha="right"); axs[0].set_ylabel("Net % per day (geometric)")
fig.suptitle("Only 2021’s mania cleared the target; every altcoin rotation lost money in 2022, 2025 and 2026", x=.06, ha="left", fontsize=12, fontweight="bold"); fig.subplots_adjust(left=.06, right=.99, top=.82, bottom=.08, wspace=.06); fig.savefig(R / "by_year.png"); plt.close()

L = []; P = L.append; f3 = lambda x: f"{x:+.3f}%"
for w in ("FULL", "EXMANIA", "RECENT"):
    P(f"\n**{W[w]}**\n\n| Strategy | Net/day (geo) | Net/day (avg) | CAGR | $50k becomes | Max DD | Sharpe | Calmar | Trades | Win | 2× cost net/day | Ex-top-3 alts net/day |\n|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|")
    for n in S + B:
        b = c[n]["base"][w]; x = c[n].get("extop3"); P(f"| {n} | {f3(b['daily_geo'])} | {f3(b['daily_arith'])} | {b['CAGR']:+.1f}% | ${b['end50k']:,.0f} | {b['maxDD']:.1f}% | {b['sharpe']:.2f} | {b['calmar']:.2f} | {b['trades']} | {b['win']:.0f}% | {f3(c[n]['cost2x'][w]['daily_geo'])} | {f3(x[w]['daily_geo']) if x else '–'} |")
P("\n<!--YEARS-->\n\n| Strategy | Row | " + " | ".join(ys) + " |\n|---|---|" + "--:|" * 6)
for n in S + B:
    rows = [("Net/day", "base", "daily_geo", f3), ("Return", "base", "CAGR", None), ("Max DD", "base", "maxDD", lambda x: f"{x:.0f}%"), ("Sharpe", "base", "sharpe", lambda x: f"{x:.2f}"), ("2× cost", "cost2x", "daily_geo", f3)] + ([("Ex-top-3", "extop3", "daily_geo", f3)] if n in S else [])
    for lab, a, k, f in rows:
        if lab == "Return": f = lambda x: x; vals = [f"{100*(c[n]['base'][y]['end50k']/50000-1):+.0f}%" for y in ys]
        else: vals = [f(c[n][a][y][k]) for y in ys]
        P(f"| {n if lab == 'Net/day' else ''} | {lab} | " + " | ".join(vals) + " |")
P("\n<!--REGIME-->\n\n| Strategy (cash / BTC / alts, % of capital) | " + " | ".join(W.values()) + " |\n|---|" + "--:|" * 9)
for n in S: P(f"| {n} | " + " | ".join(f"{100-c[n]['base'][w]['expo']:.0f}/{c[n]['base'][w]['btc']:.0f}/{c[n]['base'][w]['alts']:.0f}" for w in W) + " |")
P("\n<!--ROBUST-->\n\n| Test | S3 Majors Core | S1 Regime Rotator | S2 Trend Leaders |\n|---|---|---|---|")
rnd = {n: J("random_" + n[:2]) for n in S}
for w in ("FULL", "EXMANIA", "RECENT"): P(f"| Plateau {W[w]}: net/day min / median / max | " + " | ".join("{:.3f} / {:.3f} / {:.3f}".format(*np.quantile([q[w]["daily_geo"] for q in pl[n]], [0, .5, 1])) for n in S) + " |")
for w in ("FULL", "EXMANIA", "RECENT"): P(f"| Plateau {W[w]}: neighbours profitable | " + " | ".join(f"{sum(q[w]['daily_geo'] > 0 for q in pl[n])} of {len(pl[n])}" for n in S) + " |")
for m in ("timing", "selection"):
    for w in ("FULL", "EXMANIA", "RECENT"): P(f"| Beats random {m}, {W[w]} | " + " | ".join(f"{rnd[n][m][w]['pctile']:.0f}% of runs" if m in rnd[n] else "n/a" for n in S) + " |")
for w in ("FULL", "EXMANIA", "RECENT"): P(f"| 95% bootstrap range, {W[w]} | " + " | ".join(f"{c[n]['boot'][w]['lo']:+.3f}% to {c[n]['boot'][w]['hi']:+.3f}%" for n in S) + " |")
P("| Chance true rate ≥0.30%/day (bootstrap, 2021–2026) | " + " | ".join(f"{100*c[n]['boot']['FULL']['p_gt_030']:.1f}%" for n in S) + " |")
P("| P(Sharpe > 0) / deflated for all in-sample trials | " + " | ".join(f"{c[n]['dsr']['psr0']:.2f} / {c[n]['dsr']['dsr']:.2f}" for n in S) + " |"); P("| Worst single day | " + " | ".join(f"{c[n]['worst_day']:.1f}% ({c[n]['worst_day_date']})" for n in S) + " |")
P("| Top-3 alts removed | " + " | ".join(", ".join(c[n]["top3"]) for n in S) + " |")
P("\n<!--CAP-->\n\n| Account size | S3: p95 order as % of daily volume / extra slippage per day | S1 | S2 |\n|---|---|---|---|")
for X in ("50000", "100000", "250000", "500000", "1000000"): P(f"| ${int(X):,} | " + " | ".join(f"{c[n]['capacity'][X]['part_p95']:.3f}% / {c[n]['capacity'][X]['drag_pct_day']:.3f}%" for n in S) + " |")
(R / "tables.md").write_text("\n".join(L)); print("\n".join(L))
