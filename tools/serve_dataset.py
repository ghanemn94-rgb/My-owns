"""بيانات الإرسال المفتوحة (Zenodo 14035408، CC BY-SA 4.0) ← مجاميع بس.

python tools/serve_dataset.py [ملف.xlsx]      بدون ملف ينزله من Zenodo.
الناتج ما فيه رموز لاعبين ولا سجلات مفردة. رخصة الناتج نفس رخصة الأصل.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import urllib.request
from collections import Counter
from pathlib import Path
from statistics import median

URL = "https://zenodo.org/api/records/14035408"
OUT = Path(__file__).parents[1] / "padel" / "library" / "content" / "serve_pro.json"


def fetch(into: Path) -> Path:
    r = json.load(urllib.request.urlopen(URL, timeout=30))
    lic = r["metadata"]["license"]["id"]
    if lic not in ("cc-by-4.0", "cc-by-sa-4.0", "cc-zero", "cc0-1.0"):
        raise SystemExit(f"الرخصة {lic} ما تسمح. ما نزلنا شي.")
    f = next(x for x in r["files"] if x["key"].endswith(".xlsx"))
    raw = urllib.request.urlopen(f["links"]["self"], timeout=60).read()
    if (kind := f["checksum"].split(":"))[0] != "md5" or hashlib.md5(raw).hexdigest() != kind[1]:
        raise SystemExit("الملف وصل ناقص أو متغير")
    p = into / "serve.xlsx"
    p.write_bytes(raw)
    return p


def rate(rows: list[dict], key: str) -> dict:
    n, w = Counter(r[key] for r in rows), Counter(r[key] for r in rows if r["won"])
    return {str(k): dict(n=c, server_won=round(100 * w[k] / c, 1)) for k, c in n.most_common() if k and c >= 100}


def main(path: Path) -> dict:
    import openpyxl

    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
    it = ws.iter_rows(values_only=True)
    head = [str(h).strip() for h in next(it)]
    rows = [dict(zip(head, r)) for r in it if any(v is not None for v in r)]
    for r in rows:
        r["won"] = str(r["score_point"]).strip() == "w"
        r["place"] = str(r["serve_dir"] or "").rsplit("_", 1)[0].lower()
        r["serve_n"] = {1: "first", 2: "second"}.get(r["serve_n"])
    out = dict(
        source=dict(title="Serve tactics in professional men's padel", by="Mauro, Mario", doi="10.5281/zenodo.14035408", licence="CC BY-SA 4.0", change="Counted into totals by us. Player codes and single rows are removed."),
        who="Professional men only. Not a target or a grade for an amateur.", serves=len(rows), matches=len({r["match"] for r in rows}), server_won=round(100 * sum(r["won"] for r in rows) / len(rows), 1),
        by_place=rate(rows, "place"), by_formation=rate(rows, "serve_tactic"), by_serve=rate(rows, "serve_n"), return_shot=dict(Counter(str(r["return_shot"]) for r in rows if r["return_shot"]).most_common()), shots_per_point_median=median(int(r["shots_point"]) for r in rows if r["shots_point"]),
    )
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return out


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as t:
        print(json.dumps(main(Path(sys.argv[1]) if len(sys.argv) > 1 else fetch(Path(t))), indent=1))
