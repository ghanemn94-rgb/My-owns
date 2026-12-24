"""محول صغير لملف دليل التصوير: عناوين، قوائم، جداول، وخط عريض."""

import re
from html import escape

from markupsafe import Markup


def render(t: str) -> Markup:
    b = lambda s: re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(s))
    out, mode = [], None
    for ln in t.splitlines() + [""]:
        ln = ln.strip()
        kind = "table" if ln.startswith("|") else "ol" if re.match(r"\d+\. ", ln) else "ul" if ln.startswith("- ") else None
        if kind != mode:
            if mode:
                out.append(f"</{mode}>")
            if kind:
                out.append(f"<{kind}>")
            mode = kind
        if kind == "table":
            if not re.match(r"^\|[-| ]+\|$", ln):
                tag = "td" if out[-1] != "<table>" else "th"
                out.append("<tr>" + "".join(f"<{tag}>{b(c.strip())}</{tag}>" for c in ln.strip("|").split("|")) + "</tr>")
        elif kind:
            out.append(f"<li>{b(ln.split(' ', 1)[1])}</li>")
        elif ln.startswith("#"):
            n = len(ln) - len(ln.lstrip("#"))
            out.append(f"<h{n}>{b(ln.lstrip('# '))}</h{n}>")
        elif ln:
            out.append(f"<p>{b(ln)}</p>")
    return Markup("\n".join(out))
