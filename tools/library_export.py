"""المكتبة ← ملفات: seed.sql لـ Supabase، وJSON وCSV للمراجعة. python tools/library_export.py [مجلد]"""

from __future__ import annotations

import csv
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from padel.db import DB  # noqa: E402
from padel.library import KINDS, RELS  # noqa: E402
from padel.library.store import Store, _cell  # noqa: E402

q = lambda v: "null" if v is None else "'" + str(v).replace("'", "''") + "'"


def rows(table: str, cols: str, data: list[tuple], end: str) -> str:
    out = []
    for i in range(0, len(data), 200):
        out.append(f"insert into padel.{table}({cols}) values\n" + ",\n".join("(" + ",".join(map(q, r)) + ")" for r in data[i:i + 200]) + f"\n{end};")
    return "\n".join(out)


def seed(d: dict) -> str:
    """ينعاد بأمان: المعدّل من لوحة الإدارة (locked) ما نلمسه."""
    kind = {x["id"]: x["kind"] for x in d["items"]}
    I = "id kind category level name_ar name_en body evidence origin content_hash".split()
    keep = "on conflict (id) do update set " + ",".join(f"{c}=excluded.{c}" for c in I[2:]) + ",version=padel.kb_item.version+1,status='unreviewed',reviewer=null,reviewed_at=null,updated_at=now() where not padel.kb_item.locked and padel.kb_item.content_hash<>excluded.content_hash"
    S = "id kind publisher title url licence class access".split()
    return "\n".join([
        "-- Built by tools/library_export.py. Do not edit by hand. Text is ours; sources stay with their owners.", "begin;",
        rows("kb_kind", "kind", [(k,) for k in KINDS], "on conflict do nothing"),
        rows("kb_rel", "src_kind,rel,dst_kind", sorted(RELS), "on conflict do nothing"),
        rows("kb_source", ",".join(S), [tuple(s[c] for c in S) for s in d["sources"]], "on conflict (id) do update set " + ",".join(f"{c}=excluded.{c}" for c in S[1:])),
        rows("kb_item", ",".join(I), [(x["id"], x["kind"], x["category"], x["level"], x["name"]["ar"], x["name"]["en"], json.dumps(x["body"], ensure_ascii=False), x["evidence"], x["origin"], x["content_hash"]) for x in d["items"]], keep),
        rows("kb_item_source", "item_id,source_id", [(x["id"], s) for x in d["items"] for s in x["sources"]], "on conflict do nothing"),
        rows("kb_link", "src,src_kind,rel,dst,dst_kind", [(l["src"], kind[l["src"]], l["rel"], l["dst"], kind[l["dst"]]) for l in d["links"]], "on conflict do nothing"),
        "commit;", ""])


def table(path: Path, head: list[str], data) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows([_cell(v) for v in r] for r in data)


def main(out: Path) -> None:
    with tempfile.TemporaryDirectory() as t:
        s = Store(DB(Path(t) / "x.db"))
        s.sync()
        d = s.dump()
    (ROOT / "supabase" / "seed.sql").write_text(seed(d), encoding="utf-8")
    out.mkdir(parents=True, exist_ok=True)
    src = {s["id"]: s for s in d["sources"]}
    use: dict[str, list] = {}
    for x in d["items"]:
        for i in x["sources"]:
            use.setdefault(i, []).append(x["id"])
    by = lambda k: [x for x in d["items"] if x["kind"] == k]
    table(out / "DATA_SOURCE_REGISTER.csv", ["id", "kind", "publisher", "title", "url", "licence", "class", "how_we_read_it", "items_using_it"], ((s["id"], s["kind"], s["publisher"], s["title"], s["url"], s["licence"], s["class"], s["access"], len(use.get(s["id"], []))) for s in d["sources"]))
    may = {"A": ("yes", "yes"), "B": ("yes, with credit", "yes, with credit"), "C": ("no", "no"), "D": ("no, facts in our words and a link", "no"), "E": ("no", "no")}
    table(out / "LICENSE_REGISTER.csv", ["id", "url", "licence", "class", "copy_text_or_media_commercially", "redistribute", "train_a_model"], ((s["id"], s["url"], s["licence"], s["class"], *may[s["class"]], "no") for s in d["sources"]))
    table(out / "SCIENTIFIC_RESEARCH_REGISTER.csv", ["id", "title", "authors", "year", "journal", "doi", "licence", "read", "players", "sample", "found_en", "found_ar", "limits_en", "title_confirmed"], ((x["id"], x["name"]["en"], b.get("by", ""), b.get("year", ""), b.get("journal", ""), b["doi"], b["licence"], b["read"], b.get("who", ""), (b.get("sample") or {}).get("en", ""), (b.get("found") or {}).get("en", ""), (b.get("found") or {}).get("ar", ""), (b.get("limits") or {}).get("en", ""), b.get("title_ok", "yes")) for x in by("study") for b in [x["body"]]))
    shot = {}
    for l in d["links"]:
        if l["rel"] == "shown_in":
            shot.setdefault(l["dst"], []).append(l["src"])
    table(out / "VIDEO_LIBRARY_REGISTER.csv", ["id", "title", "creator", "url", "licence", "use", "embedding_allowed", "checked_on", "opened", "matched_by", "techniques"], ((x["id"], x["name"]["en"], b["creator"], b["url"], b["licence"], b["use"], "yes", b["checked_on"], b["opened"], b["matched_by"], " ".join(shot.get(x["id"], []))) for x in by("video") for b in [x["body"]]))
    (out / "library.json").write_text(json.dumps(dict(d, items=[{k: v for k, v in x.items() if k not in ("created_at", "updated_at")} for x in d["items"]]), ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(d["items"]), len(src), len(d["links"]))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "data")
