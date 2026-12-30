"""دفتر نقدي لكل ذراع: لا سالب، لا هامش، وتسوية T+1 للأسهم. يُعاد بناؤه من السجل في كل تشغيل."""
import dataclasses
import math

from .core import DeskError, cfg, day, shift


@dataclasses.dataclass
class Book:
    market: str
    cash: list                                          # [(تاريخ التسوية، مبلغ)]
    pos: dict = dataclasses.field(default_factory=dict)  # رمز -> {qty, since, lots}

    @classmethod
    def new(cls, market, start):
        return cls(market, [(day(start), float(cfg("rules")["book"]["start_usd"]))])

    def settled(self, d):
        return sum(a for s, a in self.cash if s <= day(d))

    @property
    def total_cash(self):
        return sum(a for _, a in self.cash)

    def nav(self, prices):
        missing = [s for s in self.pos if s not in prices]
        if missing:
            raise DeskError(f"لا سعر لمراكز مفتوحة: {missing}")
        return self.total_cash + sum(p["qty"] * prices[s] for s, p in self.pos.items())

    def pay(self, d, amount):
        """يسحب من النقد المسوّى فقط."""
        d = day(d)
        if amount > self.settled(d) + 1e-6:
            raise DeskError("شراء بأكثر من النقد المسوّى")
        rest = self.settled(d) - amount
        self.cash = [(d, max(rest, 0.0))] + [(s, a) for s, a in self.cash if s > d]

    def apply(self, ev):
        """ev: تنفيذ أو توزيع أو تجزئة كما في السجل."""
        k, sym = ev["kind"], ev["symbol"]
        if k == "fill" and ev["side"] == "buy":
            self.pay(ev["date"], ev["qty"] * ev["price"] + ev["fee"])
            p = self.pos.setdefault(sym, {"qty": 0.0, "since": ev["date"], "lots": []})
            p["qty"] += ev["qty"]
            p["lots"].append({"date": ev["date"], "qty": ev["qty"]})
        elif k == "fill":
            p = self.pos.get(sym)
            if not p or ev["qty"] > p["qty"] * (1 + 1e-9):
                raise DeskError(f"بيع أكثر من المملوك: {sym}")
            d = day(ev["date"])
            lag = cfg("costs")["us"]["settle_sessions"] if self.market == "us" else 0
            self.cash.append((shift(d, lag) if lag else d, ev["qty"] * ev["price"] - ev["fee"]))
            p["qty"] -= ev["qty"]
            left = ev["qty"]
            for lot in p["lots"]:                       # الأقدم أولاً
                x = min(lot["qty"], left)
                lot["qty"] -= x
                left -= x
            p["lots"] = [x for x in p["lots"] if x["qty"] > 1e-9]
            if p["qty"] < 1e-9:
                del self.pos[sym]
        elif k == "dividend":
            self.cash.append((day(ev["date"]), ev["amount"]))
        elif k == "split":
            p = self.pos[sym]
            p["qty"] *= ev["ratio"]
            for lot in p["lots"]:
                lot["qty"] *= ev["ratio"]
        else:
            raise DeskError(f"حدث غير معروف {k}")


def plan(book, targets, prices, session, rebalance=False, whole=True, band=None, topup=False):
    """يحوّل الأوزان المستهدفة إلى أوامر. البيع أولاً، والشراء من النقد المسوّى يوم التنفيذ فقط.

    topup: إكمال تدوير بدأ قبل يوم أو يومين حين يصل نقد البيع، بلا أي تخفيف جديد."""
    r = cfg("rules")["limits"]
    nav, orders = book.nav(prices), []
    band = r["rebalance_band"] if band is None else band
    for s, p in sorted(book.pos.items()):
        w, value = targets.get(s, 0.0), p["qty"] * prices[s]
        if w <= 0:
            orders.append({"side": "sell", "symbol": s, "qty": p["qty"]})
        elif rebalance and value > w * nav * (1 + band):
            q = (value - w * nav) / prices[s]
            q = math.floor(q) if whole else q
            if q * prices[s] >= r["min_ticket_usd"]:
                orders.append({"side": "sell", "symbol": s, "qty": q})
    cash = book.settled(session) * (1 - r["cash_buffer"])
    for s, w in targets.items():
        have = book.pos.get(s, {"qty": 0})["qty"] * prices.get(s, 0)
        gap = w * nav - have
        if have and not ((rebalance or topup) and gap > band * w * nav):
            continue
        usd = min(gap, cash)
        q = usd / prices[s]
        q = math.floor(q) if whole else q
        if q > 0 and q * prices[s] >= r["min_ticket_usd"]:
            orders.append({"side": "buy", "symbol": s, "qty": q})
            cash -= q * prices[s]
    return orders
