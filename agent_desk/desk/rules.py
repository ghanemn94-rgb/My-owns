"""بوابة القواعد: آخر فحص قبل كتابة أي أمر. أي مخالفة توقف الذراع."""
import math

from . import halal
from .core import DeskError, cfg


class RuleBreak(DeskError):
    pass


def check_targets(targets):
    if any(not math.isfinite(w) or w < 0 for w in targets.values()):
        raise RuleBreak("وزن سالب أو غير صالح")
    if sum(targets.values()) > cfg("rules")["limits"]["max_gross"] + 1e-9:
        raise RuleBreak("مجموع الأوزان فوق 100٪")


def check_orders(orders, book, prices, session, table):
    spend = 0.0
    for o in orders:
        if o["side"] not in ("buy", "sell") or not o["qty"] > 0 or set(o) - {"side", "symbol", "qty"}:
            raise RuleBreak(f"أمر غير صالح {o}")
        if o["side"] == "buy":
            bad = halal.why_not(o["symbol"], table, session, book.market)
            if bad:
                raise RuleBreak(f"{o['symbol']}: {bad}")
            spend += o["qty"] * prices[o["symbol"]]
        elif o["qty"] > book.pos.get(o["symbol"], {"qty": 0})["qty"] * (1 + 1e-9):
            raise RuleBreak(f"بيع على المكشوف: {o['symbol']}")
    if spend > book.settled(session) + 1e-6:
        raise RuleBreak("شراء بأكثر من النقد المسوّى")
