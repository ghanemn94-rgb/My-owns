"""تكلفة كل أمر بحجمه الفعلي."""
from .core import cfg


def us_commission(qty, price):
    c = cfg("costs")["us"]
    fee = max(c["per_share"] * qty, c["min_order"])
    return min(fee, c["cap_of_value"] * qty * price) * (1 + c["vat"])


def fill(market, side, qty, ref):
    """يعيد (سعر التنفيذ، العمولة)."""
    c = cfg("costs")[market]
    px = ref * (1 + (1 if side == "buy" else -1) * c["slippage_bps"] / 1e4)
    return px, (us_commission(qty, px) if market == "us" else c["fee"] * qty * px)


def round_trip_bps(ticket, price):
    qty = ticket / price
    return (2 * us_commission(qty, price) / ticket) * 1e4 + 2 * cfg("costs")["us"]["slippage_bps"]
