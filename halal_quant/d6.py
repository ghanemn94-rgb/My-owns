"""Design-window scorecard of the exact frozen configurations."""
import frozen, lib, pandas as pd
D = lib.load(design=True); 
for n in frozen.SPEC['architectures']:
    s = frozen.build(D, n); r = frozen.run(D, n, '2015-01-01', '2020-12-31', s); o = r.stats(); y = r.r.groupby(r.r.index.year).apply(lambda x: 100 * ((1 + x).prod() - 1)); print(n, {k: round(float(v), 3) for k, v in o.items()}, y.round(1).to_dict())
