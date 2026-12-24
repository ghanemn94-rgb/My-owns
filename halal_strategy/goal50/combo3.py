from combo import *
print("== S1"); report(Combo([load(G + "/tracks/" + k) for k in ("focus", "swing", "earnings")], [1/3] * 3, [.0003] * 3), 20)
