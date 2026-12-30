"""ختم القواعد: أي تغيير في الأذرع أو القوالب أو الإعدادات بعد البداية يوقف التشغيل حتى يُسجَّل صراحة."""
from .core import ROOT, DeskError, sha

FROZEN = ["config/rules.toml", "config/costs.toml", "config/arms.toml", "config/readers.toml", "desk/arms/__init__.py", "desk/arms/market.py", "desk/arms/readers.py", "desk/arms/rotation.py", "desk/arms/engine.py",
          "desk/portfolio.py", "desk/costs.py", "desk/paper.py", "desk/halal.py", "desk/rules.py", "desk/gates.py", "desk/score.py", "desk/data/market.py", "desk/data/news.py", "desk/readers/__init__.py",
          "desk/core.py", "desk/ledger.py", "desk/run_daily.py", "desk/run_month.py", "desk/data/net.py", "desk/replay/__main__.py", "desk/replay/weekly.py", "desk/data/macro.py"]


def current():
    files = FROZEN + sorted(str(p.relative_to(ROOT)) for p in (ROOT / "desk/readers/prompts").glob("*.md"))
    return {f: sha((ROOT / f).read_bytes()) for f in files}


def check(ledger, now, reason=None):
    """أول تشغيل يكتب الأختام. بعده أي اختلاف خطأ، إلا إذا سُجّل سبب التعديل."""
    old, new = [r["data"] for r in ledger.of("freeze")], current()
    if old and old[-1]["files"] == new:
        return
    if old and not reason:
        diff = sorted(f for f in new.keys() | old[-1]["files"].keys() if new.get(f) != old[-1]["files"].get(f))
        raise DeskError(f"ملفات مجمّدة تغيّرت: {diff}. سجّل السبب بـ --refreeze إن كان التعديل مقصوداً")
    ledger.add("freeze", {"files": new, "reason": reason or "البداية"}, now)
