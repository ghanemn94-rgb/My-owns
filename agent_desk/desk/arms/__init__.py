"""كل ذراع دالة: تأخذ السياق وتعيد قراراً.

القرار: {"targets": {رمز: وزن}, "rebalance": bool, "note": نص} أو {"orders": [...]} أو None (لا تغيير).
الذراع لا يرى إلا ما في ctx.view المقطوع عند لحظة القرار، ولا يكتب في السجل.
"""
import dataclasses

from . import market, readers


@dataclasses.dataclass
class Ctx:
    view: object
    book: object
    session: object                 # تاريخ جلسة التنفيذ
    table: dict                     # تصنيف الحلال
    last: dict | None               # آخر قرار فيه أوزان لهذا الذراع
    forecasts: dict = dataclasses.field(default_factory=dict)   # نوع -> توقعات اليوم
    history: dict = dataclasses.field(default_factory=dict)     # نوع -> توقعات سابقة

    def asof_gap(self, d):
        """عمر القراءة بالأيام."""
        return (self.view.asof.date() - d).days


US = {"S": market.spus, "U1": market.leaders, "G1": market.gold, "U2": readers.leaders_read, "U3": readers.night_news, "U4": readers.earnings, "U5": readers.manager}
CRYPTO = {"C1": market.btc_trend, "C2": market.btc_cycle}
AI = {"U2", "U3", "U4", "U5"}
