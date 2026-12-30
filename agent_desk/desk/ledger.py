"""سجل إلحاقي: كل سطر يحمل hash السطر السابق، ورأس السلسلة يُختم زمنياً عند جهة خارجية (RFC-3161).

لكل مهمة ملف سلسلة مستقل (us, crypto, month) حتى لا تتصادم مهمتان على رأس واحد.
"""
import contextlib
import datetime as dt
import fcntl
import pathlib
import re
import subprocess
import tempfile
import urllib.request

import json

from .core import ROOT, UTC, DeskError, canonical, sha

GENESIS = "0" * 64
TSAS = ["http://timestamp.digicert.com", "http://timestamp.sectigo.com"]
SYSTEM_CA = "/etc/ssl/certs/ca-certificates.crt"


class Ledger:
    def __init__(self, name, folder=None):
        self.name, self.folder = name, pathlib.Path(folder or ROOT / "ledger")
        self.path = self.folder / f"{name}.jsonl"
        self.rows = [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines()] if self.path.exists() else []
        self.size = self.path.stat().st_size if self.path.exists() else 0
        self.verify()

    @staticmethod
    def digest(row):
        return sha(canonical({k: v for k, v in row.items() if k != "hash"}))

    def verify(self):
        prev = GENESIS
        for i, r in enumerate(self.rows):
            if r["seq"] != i or r["prev"] != prev or r["hash"] != self.digest(r):
                raise DeskError(f"سلسلة السجل {self.name} مكسورة عند السطر {i}")
            prev = r["hash"]
        return prev

    @property
    def head(self):
        return self.rows[-1]["hash"] if self.rows else GENESIS

    def add(self, type_, data, now=None):
        return self.add_all([(type_, data)], now)[0]

    def add_all(self, items, now=None):
        """يكتب عدة أسطر مرة واحدة: إما كلها أو لا شيء، فلا يبقى يوم نصف مكتوب."""
        ts = (now or dt.datetime.now(UTC)).astimezone(UTC).isoformat(timespec="seconds")
        if self.rows and ts < self.rows[-1]["ts"]:
            raise DeskError("وقت السطر أقدم من آخر سطر")
        out, prev = [], self.head
        for type_, data in items:
            row = {"seq": len(self.rows) + len(out), "ts": ts, "type": type_, "data": data, "prev": prev}
            prev = row["hash"] = self.digest(row)
            out.append(row)
        self.folder.mkdir(parents=True, exist_ok=True)
        if (self.path.stat().st_size if self.path.exists() else 0) != self.size:
            raise DeskError("السجل تغيّر من تشغيل آخر أثناء هذا التشغيل. توقفت قبل كسر السلسلة")
        with self.path.open("a", encoding="utf-8") as f:
            f.write("".join(canonical(r) + "\n" for r in out))
        self.size = self.path.stat().st_size
        self.rows += out
        return out

    def of(self, *types):
        return [r for r in self.rows if r["type"] in types]

    # ---- الختم الزمني
    def stamped(self, row):
        """وقت الختم الخارجي الصالح لهذا السطر، أو None."""
        f = self.folder / "stamps" / f"{self.name}-{row['seq']:06d}.tsr"
        try:
            return verify_stamp(f, row["hash"]) if f.exists() else None
        except DeskError:
            return None

    def audit(self):
        """يقارن كل ختم خارجي قديم بسطره. سجل أُعيد بناؤه كاملاً يمر من verify ولا يمر من هنا."""
        for f in sorted((self.folder / "stamps").glob(f"{self.name}-*.tsr")):
            seq = int(f.stem.rsplit("-", 1)[1])
            if seq >= len(self.rows) or imprint(f) != self.rows[seq]["hash"]:
                raise DeskError(f"السجل {self.name} لا يطابق ختمه الخارجي {f.name}")
        return self

    def stamp(self):
        """يختم الرأس الحالي ويتحقق من الختم. يعيد وقت الجهة الخارجية، أو None إن تعذرت كلها."""
        head, seq = self.head, len(self.rows) - 1
        d = self.folder / "stamps"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{self.name}-{seq:06d}.tsr"
        if self.rows and (when := self.stamped(self.rows[-1])):      # الختم الأقدم أقوى، فلا يُستبدل
            return {"seq": seq, "head": head, "time": when, "file": f.name}
        if f.exists() and imprint(f) != head:
            raise DeskError(f"ختم سابق لنفس السطر بمحتوى مختلف: {f.name}")
        for url in TSAS:
            try:
                with tempfile.TemporaryDirectory() as t:
                    q = pathlib.Path(t) / "q"
                    subprocess.run(["openssl", "ts", "-query", "-digest", head, "-sha256", "-cert", "-out", q], check=True, capture_output=True)
                    req = urllib.request.Request(url, q.read_bytes(), {"Content-Type": "application/timestamp-query"})
                    reply = urllib.request.urlopen(req, timeout=30).read()
                new = f.with_suffix(".new")
                new.write_bytes(reply)
                when = verify_stamp(new, head)
                new.replace(f)
                return {"seq": seq, "head": head, "tsa": url, "time": when, "file": f.name}
            except Exception:
                f.with_suffix(".new").unlink(missing_ok=True)
        return None


@contextlib.contextmanager
def lock(folder):
    """تشغيل واحد في كل وقت."""
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / ".lock", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise DeskError("تشغيل آخر يعمل الآن") from None
        yield


def imprint(tsr):
    """الـhash المكتوب داخل ملف الختم."""
    txt = subprocess.run(["openssl", "ts", "-reply", "-in", str(tsr), "-text"], capture_output=True, text=True).stdout
    part = txt.split("Message data:", 1)[-1].split("Serial number", 1)[0]
    return "".join(re.sub(r"[ -]", "", m) for m in re.findall(r"^\s+[0-9a-f]{4} - ((?:[0-9a-f]{2}[ -]){1,16})", part, re.M))


def verify_stamp(tsr, head):
    """يتحقق أن الختم يخص هذا الـhash وأنه موقّع من جهة موثوقة، ويعيد وقته."""
    r = subprocess.run(["openssl", "ts", "-verify", "-digest", head, "-in", str(tsr), "-CAfile", SYSTEM_CA], capture_output=True, text=True)
    if r.returncode or "OK" not in r.stdout + r.stderr:
        raise DeskError(f"ختم زمني غير صالح: {(r.stdout + r.stderr)[:200]}")
    txt = subprocess.run(["openssl", "ts", "-reply", "-in", str(tsr), "-text"], capture_output=True, text=True).stdout
    m = re.search(r"Time stamp: (.+?) GMT", txt)
    return dt.datetime.strptime(re.sub(r"\.\d+", "", m[1]), "%b %d %H:%M:%S %Y").replace(tzinfo=UTC).isoformat()
