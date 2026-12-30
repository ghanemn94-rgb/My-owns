"""بوابة الحلال. الأسهم: تصنيف الوسيط فقط. الكريبتو: قائمة مغلقة."""
import csv
import datetime as dt
import shutil

from .core import PRIVATE, ROOT, DeskError, cfg, day

FIELDS = ["symbol", "name", "type", "status", "checked", "impure"]      # impure: نسبة الإيراد غير المباح


def file():
    """في git فقط إذا صار المستودع خاصاً، وإلا على الجهاز."""
    old, new = PRIVATE / "universe_us.csv", ROOT / "ledger" / "universe_us.csv"
    if not cfg("rules")["privacy"]["repo_private"]:
        return old
    if old.exists() and not new.exists():
        new.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(old, new)
    return new


def load(path=None):
    path = path or file()
    if not path.exists():
        raise DeskError("جدول التصنيف غير موجود. يلزم تحديثه في جلسة تفاعلية (انظر README)")
    with open(path, encoding="utf-8") as f:
        return {r["symbol"]: r for r in csv.DictReader(f)}


def save(rows, path=None):
    path = path or file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["symbol"]))


def why_not(symbol, table, on, market="us"):
    """سبب منع الشراء، أو None إن كان مسموحاً."""
    c = cfg("rules")["halal"]
    if market in ("crypto", "crypto_paper"):              # الورقي يسمح بعملة تنتظر حكمها، ولا يغيّر قائمة الشراء
        return None if symbol in c["crypto_allowed"] + (c["crypto_paper_only"] if market == "crypto_paper" else []) else "عملة خارج القائمة المغلقة"
    r = table.get(symbol)
    if not r:
        return "بلا تصنيف"
    if r["status"] not in c["allowed"]:
        return f"التصنيف {r['status']}"
    if day(on) - day(r["checked"]) > dt.timedelta(c["max_age_days"]):
        return "التصنيف قديم"
    if r["type"] != "stock" and symbol not in c["etf_allowed"]:
        return "صندوق خارج القائمة المغلقة"
    return None


def must_exit(symbol, table):
    """مركز مفتوح فقد تصنيفه الحلال أو اختفى من الجدول. الجدول القديم أو المفقود كله لا يبيع شيئاً."""
    r = table.get(symbol)
    return bool(table) and (r["status"] if r else None) not in cfg("rules")["halal"]["allowed"]
