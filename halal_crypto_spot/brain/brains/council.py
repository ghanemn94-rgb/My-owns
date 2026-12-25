"""The whole system: 30 experts -> three learning brains (online, meta, regime) -> the plain average of the three brains' weights.
The average was fixed in advance so that no brain is picked after seeing results. It has no setting of its own. Decided at every 4h close, cost 0.20%."""
import importlib
DECIDE = "4h"; MEMBERS = ("online", "meta", "regime")
def weights(D, E): return sum(importlib.import_module("brains." + n).weights(D, E.copy()) for n in MEMBERS) / len(MEMBERS)
