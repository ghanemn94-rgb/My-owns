"""أرقام المكتبة ← ملفات docs/data اللي فيها أعداد، عشان ما ينكتب رقم باليد. python tools/library_docs.py"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from padel.db import DB  # noqa: E402
from padel.library import library  # noqa: E402
from padel.library.quality import report  # noqa: E402
from padel.library.store import Store  # noqa: E402

OUT = ROOT / "docs" / "data"
NAME = dict(technique="Techniques", mistake="Mistakes", cause="Root causes", correction="Corrections", drill="Drills", scenario="Tactical scenarios", metric="Metrics", study="Studies", video="Video links", plan="Session and plan templates", dataset="Datasets assessed", rule="Official rules", term="Shot names (Arabic, English, Spanish)", movement="Movements", indicator="Technique signs", action="Playing options", choice="Shot choice rules", zone="Court zones", phase="Shot phases")
SURE = dict(study="read in full", video="none watched", cause="not counted by source", drill="two or more publishers agree")
HEAD = "Built by `tools/library_docs.py` from the content files. Do not edit by hand.\n\n"


def main() -> None:
    with tempfile.TemporaryDirectory() as t:
        s = Store(DB(Path(t) / "x.db"))
        n = s.sync()
        again = s.sync(force=True)
        r = report(s)
    k, b = r["kinds"], library()
    urls = [x["http"] for x in json.loads((OUT / "url_check.json").read_text())["links"].values()]
    ok = sum(u == 200 for u in urls)
    doi = sum(u in (301, 302, 303, 307, 308) for u in urls)
    ti = sum(x["kind"] == "video" and x["body"]["matched_by"] == "title" for x in b.items.values())
    op = sum(x["kind"] == "video" and x["body"]["opened"] != "no" for x in b.items.values())
    ids = lambda L: ", ".join(f"`{x}`" for x in L) or "none"

    m = "\n".join(f"| {NAME[i]} | {x['target'] or '–'} | {x['n']} | {x['sourced'] if i not in ('cause', 'video', 'metric', 'plan', 'dataset') else '–'} | {x['reviewed']} | {max(0, x['target'] - x['n']) if x['target'] else '–'} |" for i, x in k.items())
    T = "\n".join(f"| {x['name']['en']} | {x['category']} | {x['mistakes']} | {x['drills']} | {x['scenarios']} | {x['studies']} | {x['videos']} | {'yes' if x['ok'] else 'no'} |" for x in sorted(r["techniques"].values(), key=lambda x: (x["category"], x["name"]["en"])))
    (OUT / "CONTENT_COVERAGE.md").write_text(f"""# Content coverage

{HEAD}| Category | Target | Imported | Two or more independent publishers | Reviewed by a person | Remaining |
|---|---|---|---|---|---|
{m}

- For studies, the fourth column counts papers read in full. The rest were read as abstracts.
- "Reviewed by a person" is 0 because no coach has reviewed anything. The owner chose this.
- Videos are links. Each link, title and channel was checked, and the match to a technique rests on a written summary of the lesson (on the title alone for {ti}). {op} were opened in the owner's browser and had their captions or stills read. **None was watched from start to finish.** Where an item cites a video, it rests on what the coach says in the captions.
- The targets were not filled with reworded copies. What is short stays short.

## By technique

| Technique | Group | Mistakes | Drills | Scenarios | Studies | Video links | Two publishers |
|---|---|---|---|---|---|---|---|
{T}
""", encoding="utf-8")

    (OUT / "DATA_QUALITY_REPORT.md").write_text(f"""# Data quality

{HEAD}| Check | Result |
|---|---|
| Items, links, sources | {sum(x['n'] for x in k.values())}, {r['links']}, {r['sources']} |
| Mistakes without a cause, correction or technique | {len([y for v in r['gaps']['mistake'].values() for y in v])} |
| Corrections without a drill | {len(r['gaps']['correction']['practised_by'])} |
| Techniques without a drill | {ids(r['gaps']['technique']['<trains'])} |
| Techniques without a video link | {ids(r['gaps']['technique']['shown_in'])} |
| Missing Arabic or English | {ids(r['untranslated'])} |
| Items without a source | {ids(r['no_source'])} |
| Percentages without a source | {ids(r['percent_without_source'])} |
| Near-duplicate pairs | {'; '.join(f'`{a}` and `{c}`' for a, c, _ in r['duplicates']) or 'none'} |
| Sources disagree | {ids(r['disagree'])}. The app shows both views |
| Licence class does not match its text | {ids(r['licence_mismatch'])} |
| Data in the repository with unclear rights | {ids(r['restricted_downloaded'])}. It was there before this work |
| Source classes | {', '.join(f'{a}: {c}' for a, c in r['licence'].items())} |
| Article and study links | {len(urls)} tried, {ok} pages answered 200, {doi} study DOIs are registered and forward to the publisher, {sum((u or 0) >= 400 for u in urls)} refuse automated reading, {sum(not u for u in urls)} not reachable (`url_check.json`) |
| Video links | {k['video']['n']} answered YouTube's public embed check on 2026-12-29 |

The same report, live, is at `/admin/kb`.
""", encoding="utf-8")

    parts = []
    for kind in ("technique", "movement", "mistake", "cause", "scenario", "action", "choice", "rule", "term", "indicator", "drill"):
        L = sorted((x for x in b.items.values() if x["kind"] == kind), key=lambda x: (x["category"], x["name"]["en"]))
        parts.append(f"## {NAME[kind]} ({len(L)})\n\n| Id | Group | English | Arabic | Evidence |\n|---|---|---|---|---|\n" + "\n".join(f"| `{x['id'][4:]}` | {x['category']} | {x['name']['en']} | {x['name']['ar']} | {x['evidence'].replace('_', ' ')} |" for x in L))
    (OUT / "PADEL_KNOWLEDGE_BASE.md").write_text(f"""# Padel knowledge base

{HEAD}An index. Full text, sources and links are in `library.json`, and in the app at `/library`. Every id starts with `gkb.`.
Every mistake has one correction with the same name (`gkb.m.…` and `gkb.c.…`).

Evidence: **multi source** means two or more independent publishers say it. **single source** means one does. **conflicting** means they disagree. **official full** means the 2026 FIP text was read in full and the rule is in our words. **official older** means it was only found in an older edition. Nothing here was approved by a coach.

{chr(10).join(p + chr(10) for p in parts)}""", encoding="utf-8")

    (OUT / "IMPORT_REPORT.md").write_text(f"""# Import report

{HEAD}| Run | Added | Updated | Unchanged | Kept (edited by the admin) |
|---|---|---|---|---|
| First run on an empty database | {n['added']} | {n['updated']} | {n['unchanged']} | {n['kept']} |
| Forced second run | {again['added']} | {again['updated']} | {again['unchanged']} | {again['kept']} |

- The app imports when it starts, only if the content changed.
- An item edited in the admin page is locked. A later import never overwrites it.
- A file loaded in the admin page adds new items as unreviewed. If an item exists and differs, it is reported and not changed.
- An old database upgrades itself and keeps its rows. A test covers it.
- Every import is recorded in `kb_import`, and every edit in `kb_revision`.

## Datasets

| Dataset | Licence | Class | Downloaded | Use |
|---|---|---|---|---|
""" + "\n".join(f"| [{x['name']['en']}]({x['body']['url']}) | {x['body']['licence']} | {x['body']['class']} | {x['body']['got']} | {x['body']['used']['en']} {(x['body'].get('why') or {}).get('en', '')} |" for x in b.items.values() if x["kind"] == "dataset") + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
