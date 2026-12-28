"""Prints the event study from table.pkl: average, average without the top 5%, median, by group."""
import sys, pathlib
import numpy as np, pandas as pd
OUT = pathlib.Path("/tmp/claude-0/s/746854440310/scratchpad/design-N"); pd.set_option("display.width", 260); pd.set_option("display.max_columns", 50); pd.set_option("display.max_rows", 500)
T = pd.read_pickle(OUT / "table.pkl"); T["y"] = T.ts.dt.year; T["k2"] = np.where((T.kind == "new_pair") & (T.subkind == "krw_market"), "new_pair_krw", T.kind)
t5 = lambda x: (lambda s: s[: len(s) - int(np.ceil(.05 * len(s)))].mean() if len(s) else np.nan)(np.sort(x.dropna().to_numpy()))
HH = [1, 5, 15, 60, 240, 1440, 4320, 10080]


def show(g, cols, name):
    cols = [c for c in cols if c in g.obj.columns]
    rows = []
    for k, x in g: rows.append([k, len(x)] + sum([[100 * x[c].mean(), 100 * t5(x[c]), 100 * x[c].median()] for c in cols ], []))
    d = pd.DataFrame(rows, columns=pd.MultiIndex.from_tuples([("", name), ("", "n")] + [(c, m) for c in cols for m in ("avg", "trim", "med")])); print(d.round(1).to_string(index=False)); print()


if __name__ == "__main__":
    for c in (["pre1440", "pre60", "gone60", "r5", "r15"], ["r60", "r240", "r1440", "r4320", "r10080"]): show(T.groupby(["exchange", "k2"]), c, "group")
    for m in HH: T[f"x{m}"] = T[f"r{m}"] - T[f"b{m}"]
    show(T.groupby(["exchange", "k2"]), ["x60", "x240", "x1440", "x4320", "x10080"], "minus BTC")
