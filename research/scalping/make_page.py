"""Build a single-file HTML page from REPORT.md (same content, readable tables, one chart per market).

  python make_page.py REPORT.md OUT.html

The page is generated from the Markdown report only, so its numbers cannot differ from the report's.
Only the Markdown subset that make_report.py emits is supported.
"""
import html
import re
import sys

TITLE = "Scalping Strategies Evidence Report"
SEARCH = ("Research report ranking intraday long-only trading strategies for PAXG, Bitcoin and Shariah-compliant U.S. stocks, "
          "tested on 1-minute data. Readers compare ranked tables and bar charts of average daily net return against a 0.2% "
          "daily target, then read trading guidelines and a conclusion for each market. A long document page with a contents "
          "list and wide data tables; a backtest study or strategy evaluation.")


def slug(text, seen):
    s = re.sub(r"[^a-z0-9 \-]", "", text.lower()).strip().replace(" ", "-")
    base, k = s, 1
    while s in seen:
        k += 1
        s = f"{base}-{k}"
    seen.add(s)
    return s


def host(url):
    m = re.match(r"https?://([^/]+)", url)
    h = m.group(1) if m else url
    return h[4:] if h.startswith("www.") else h


def inline(t):
    t = html.escape(t, quote=False)
    codes = []

    def stash(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    t = re.sub(r"`([^`]+)`", stash, t)
    t = re.sub(r"&lt;(https?://.+?)&gt;", lambda m: f'<a class="ext" href="{m.group(1)}" rel="noopener">{host(html.unescape(m.group(1)))}</a>', t)
    t = re.sub(r"\[([^\]]+)\]\((#[^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[(\d+)\]", r'<a class="cite" href="#ref-\1">[\1]</a>', t)
    t = t.replace("(top 3)", '<span class="pill">top 3</span>')
    return re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", t)


NUM = re.compile(r"^[+−\-]?\$?[\d.,]+%?(\s*\(.*\))?(\s*/\s*[+−\-]?[\d.,]+%?)?$")


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def table(lines):
    head, body = cells(lines[0]), [cells(l) for l in lines[2:]]
    ranked = head[0] == "Rank"
    out = [f'<div class="tbl-wrap" tabindex="0"><table class="{"ranked" if ranked else "plain"}"><thead><tr>']
    out += [f"<th>{inline(h)}</th>" for h in head]
    out.append("</tr></thead><tbody>")
    for r in body:
        top = any("(top 3)" in c for c in r)
        out.append('<tr class="top3">' if top else "<tr>")
        for c in r:
            cls = ' class="n"' if NUM.match(c) else ""
            out.append(f"<td{cls}>{inline(c)}</td>")
        out.append("</tr>")
    out.append("</tbody></table></div>")
    return "".join(out), head, body


def pct(cell):
    """The figure of a table cell as a number and as the report wrote it."""
    m = re.search(r"([+−\-]?)(\d+\.\d+)%", cell)
    return (-1 if m.group(1) in ("−", "-") else 1) * float(m.group(2)), m.group(0)


def chart(title, rows, lo, hi, target=0.2):
    """Row list: name, bar from the zero line, figure. One scale for all three markets."""
    span = hi - lo
    x = lambda v: (v - lo) / span * 100
    out = [f'<figure class="viz"><figcaption>{html.escape(title)}</figcaption>',
           '<div class="viz-axis" aria-hidden="true"><span></span><span class="viz-ticks">']
    out.append(f'<i style="left:{x(0.0):.2f}%">0</i>')
    out.append(f'<i class="tg" style="left:{x(target):.2f}%">+{target:.1f}%</i></span><span></span></div>')
    for name, (val, label), trades, mdd, top in rows:
        left, width = x(min(val, 0.0)), abs(val) / span * 100
        tip = f"{name}: {label} a day, {trades} trades, max drawdown {mdd}"
        out.append(f'<div class="viz-row{" top" if top else ""}" tabindex="0" title="{html.escape(tip, quote=True)}">'
                   f'<span class="nm">{html.escape(name)}</span><span class="trk">'
                   f'<b class="{"pos" if val >= 0 else "neg"}" style="left:{left:.2f}%;width:{width:.2f}%"></b></span>'
                   f'<span class="val">{label}</span></div>')
    out.append("</figure>")
    return "".join(out)


def convert(md):
    lines = md.split("\n")
    seen, toc, body, charts = set(), [], [], []
    i, section, h1 = 0, "", ""
    while i < len(lines):
        l = lines[i]
        if not l.strip():
            i += 1
        elif l.startswith("```"):
            j = i + 1
            while not lines[j].startswith("```"):
                j += 1
            body.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>")
            i = j + 1
        elif l.startswith("# "):
            h1 = l[2:]
            i += 1
        elif l.startswith("## "):
            section = l[3:]
            sid = slug(section, seen)
            toc.append((sid, section))
            body.append(f'<h2 id="{sid}">{inline(section)}</h2>')
            i += 1
        elif l.startswith("### "):
            body.append(f'<h3 id="{slug(l[4:], seen)}">{inline(l[4:])}</h3>')
            i += 1
        elif l.startswith("|"):
            j = i
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            htm, head, rows = table(lines[i:j])
            if head[0] == "Rank" and section.endswith("ranked strategies"):
                charts.append((section.split(":")[0], [(re.sub(r"\*\*|\(top 3\)", "", r[1]).strip(), pct(r[8]), r[7], r[9], "(top 3)" in r[1])
                                                       for r in rows]))
            body.append(htm)
            i = j
        elif l.startswith("- "):
            j = i
            while j < len(lines) and lines[j].startswith("- "):
                j += 1
            body.append("<ul>" + "".join(f"<li>{inline(x[2:])}</li>" for x in lines[i:j]) + "</ul>")
            i = j
        elif re.match(r"^\d+\. ", l):
            j = i
            while j < len(lines) and re.match(r"^\d+\. ", lines[j]):
                j += 1
            items = [re.match(r"^(\d+)\. (.*)$", x).groups() for x in lines[i:j]]
            body.append('<ol class="refs">' + "".join(f'<li id="ref-{n}" value="{n}">{inline(t)}</li>' for n, t in items) + "</ol>")
            i = j
        else:
            j = i
            while j < len(lines) and lines[j].strip() and not re.match(r"^(#|\||- |```|\d+\. )", lines[j]):
                j += 1
            body.append(f"<p>{inline(' '.join(lines[i:j]))}</p>")
            i = j
    return h1, toc, body, charts


CSS = """
:root{
  /* layout: contents rail on the left, one reading column; wide tables scroll inside their own box */
  --paper:#f4f6f8; --surface:#ffffff; --ink:#17212b; --muted:#566473; --rule:#dde3e9; --accent:#0d5f8a; --tint:#eaf3f8;
  --grid:#e7e7e7; --base:#c2c2c2; --pos:#257de0; --neg:#ec4647;
  --display:"Source Serif 4",Georgia,"Times New Roman",serif;
  --body:"IBM Plex Sans",system-ui,-apple-system,"Segoe UI",sans-serif;
  --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){color-scheme:dark;
    --paper:#0e1317; --surface:#161c22; --ink:#e7ecf1; --muted:#9aa7b4; --rule:#2a343e; --accent:#74bde6; --tint:#1a2a36;
    --grid:#303030; --base:#474747; --pos:#338ced; --neg:#eb6263;}
}
:root[data-theme="dark"]{color-scheme:dark;
  --paper:#0e1317; --surface:#161c22; --ink:#e7ecf1; --muted:#9aa7b4; --rule:#2a343e; --accent:#74bde6; --tint:#1a2a36;
  --grid:#303030; --base:#474747; --pos:#338ced; --neg:#eb6263;}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:16px}
@media (prefers-reduced-motion: reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.6 var(--body)}
a{color:var(--accent);text-underline-offset:2px}
a:focus-visible,.tbl-wrap:focus-visible,.viz-row:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.shell{display:grid;grid-template-columns:232px minmax(0,1fr);gap:40px;max-width:1440px;margin:0 auto;padding:32px 24px 80px}
nav.toc{position:sticky;top:24px;align-self:start;max-height:calc(100vh - 48px);overflow:auto;font-size:14px;line-height:1.35}
nav.toc p{margin:0 0 10px;font-weight:600;color:var(--muted);font-size:12px;letter-spacing:.06em;text-transform:uppercase}
nav.toc ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:9px}
nav.toc a{color:var(--ink);text-decoration:none}
nav.toc a:hover{color:var(--accent);text-decoration:underline}
details.toc-m{display:none}
main{min-width:0}
header.top{border-bottom:1px solid var(--rule);padding-bottom:20px;margin-bottom:8px}
h1{font:600 clamp(28px,4vw,40px)/1.15 var(--display);margin:0 0 12px;text-wrap:balance;max-width:24ch}
h2{font:600 26px/1.2 var(--display);margin:56px 0 14px;padding-top:20px;border-top:1px solid var(--rule);text-wrap:balance}
main>h2:first-of-type{border-top:0;margin-top:26px;padding-top:0}
h3{font:600 18px/1.3 var(--body);margin:32px 0 10px;text-wrap:balance}
p,ul,ol.refs{max-width:76ch}
header.top p{color:var(--muted);margin:0}
ul{padding-left:20px;display:flex;flex-direction:column;gap:8px;margin:12px 0}
code{font:0.88em var(--mono);background:var(--tint);padding:1px 5px;border-radius:4px;overflow-wrap:anywhere}
pre{background:var(--surface);border:1px solid var(--rule);border-radius:8px;padding:14px 16px;overflow-x:auto;max-width:100%}
pre code{background:none;padding:0;font-size:13px;line-height:1.55}
a.cite{text-decoration:none;font-size:.86em;font-variant-numeric:tabular-nums}
a.cite:hover{text-decoration:underline}
.tbl-wrap{overflow-x:auto;background:var(--surface);border:1px solid var(--rule);border-radius:8px;margin:16px 0 20px}
table{border-collapse:collapse;width:100%;font-size:13.5px;line-height:1.45}
th,td{padding:9px 12px;text-align:left;vertical-align:top;border-bottom:1px solid var(--rule)}
tbody tr:last-child td{border-bottom:0}
th{font-weight:600;color:var(--muted);font-size:12px;background:var(--surface);position:sticky;top:0;white-space:normal}
td.n{font-variant-numeric:tabular-nums;white-space:nowrap}
table.plain td:first-child{font-weight:500}
table.ranked{min-width:1500px}
table.ranked td:nth-child(2){min-width:190px;font-weight:500}
table.ranked td:nth-child(4),table.ranked td:nth-child(5),table.ranked td:nth-child(6){min-width:220px}
table.ranked td:nth-child(7),table.ranked td:nth-child(11),table.ranked td:nth-child(12){min-width:150px}
table.ranked td:nth-child(9){font-variant-numeric:tabular-nums;white-space:nowrap}
tr.top3 td{background:var(--tint)}
.pill{display:inline-block;margin-left:6px;padding:0 7px;border:1px solid var(--accent);color:var(--accent);border-radius:999px;font:600 11px/18px var(--body);white-space:nowrap;vertical-align:1px}
ol.refs{padding-left:34px;font-size:14px;display:flex;flex-direction:column;gap:8px}
ol.refs li{overflow-wrap:anywhere}
ol.refs li:target{background:var(--tint);outline:6px solid var(--tint);border-radius:2px}
.glance{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:16px;margin:18px 0 6px}
.viz{margin:0;background:var(--surface);border:1px solid var(--rule);border-radius:8px;padding:14px 14px 12px;min-width:0}
.viz figcaption{font-weight:600;font-size:15px;margin-bottom:8px}
.viz-axis,.viz-row{display:grid;grid-template-columns:minmax(0,42%) minmax(0,1fr) 62px;column-gap:10px;align-items:center}
.viz-ticks{position:relative;height:16px}
.viz-ticks i{position:absolute;transform:translateX(-50%);font:normal 11px/16px var(--body);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap}
.viz-ticks i.tg{color:var(--ink);font-weight:600}
.viz-row{padding:3px 0;font-size:12.5px;line-height:1.25;border-radius:4px}
.viz-row:hover,.viz-row:focus-visible{background:var(--tint)}
.viz-row .nm{color:var(--ink);overflow-wrap:anywhere}
.viz-row.top .nm{font-weight:600}
.viz-row .val{text-align:right;font-variant-numeric:tabular-nums;color:var(--ink)}
.trk{position:relative;height:18px;background:GRID}
.trk b{position:absolute;top:4px;height:10px}
.trk b.pos{background:var(--pos);border-radius:0 4px 4px 0}
.trk b.neg{background:var(--neg);border-radius:4px 0 0 4px}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:13px;color:var(--muted);margin:10px 0 0}
.legend span{display:inline-flex;align-items:center;gap:6px}
.legend i{display:inline-block;width:12px;height:10px;border-radius:2px}
.legend i.t{width:2px;height:14px;border-radius:0;background:var(--ink)}
@media (max-width: 980px){
  .shell{grid-template-columns:minmax(0,1fr);padding:20px 16px 64px;gap:0}
  nav.toc{display:none}
  details.toc-m{display:block;margin:14px 0 0;border:1px solid var(--rule);border-radius:8px;background:var(--surface);padding:10px 14px;font-size:14px}
  details.toc-m summary{cursor:pointer;font-weight:600}
  details.toc-m ol{list-style:none;margin:10px 0 2px;padding:0;display:flex;flex-direction:column;gap:9px}
  h2{margin-top:44px;font-size:23px}
}
@media (max-width: 440px){
  .glance{grid-template-columns:minmax(0,1fr)}
  .viz-axis,.viz-row{grid-template-columns:minmax(0,1fr) 62px}
  .viz-axis span:first-child{display:none}
  .viz-row .nm{grid-column:1 / -1}
}
"""


def page(md):
    h1, toc, body, charts = convert(md)
    lo, hi = -0.15, 0.25
    for _, rows in charts:
        lo = min(lo, min(r[1][0] for r in rows) - 0.01)
        hi = max(hi, max(r[1][0] for r in rows) + 0.03)
    x = lambda v: (v - lo) / (hi - lo) * 100
    grid = ",".join([f"linear-gradient(var(--ink),var(--ink)) {x(0.2):.2f}% 0/2px 100% no-repeat",
                     f"linear-gradient(var(--base),var(--base)) {x(0.0):.2f}% 0/1px 100% no-repeat"]
                    + [f"linear-gradient(var(--grid),var(--grid)) {x(t):.2f}% 0/1px 100% no-repeat" for t in (-0.1, 0.1)])
    glance = ('<section aria-label="Average daily net return of each ranked strategy against the 0.2% target">'
              '<h3 id="at-a-glance">At a glance: every ranked strategy against the target</h3>'
              "<p>Out-of-sample average daily net return of the 20 ranked strategies in each market, drawn to one scale. "
              "The dark line is the 0.2% a day target; the faint lines mark every 0.1%. Every figure is also in the ranked tables below.</p>"
              '<div class="glance">' + "".join(chart(t, r, lo, hi) for t, r in charts) + "</div>"
              '<p class="legend"><span><i style="background:var(--pos)"></i>net gain</span>'
              '<span><i style="background:var(--neg)"></i>net loss</span><span><i class="t"></i>target, +0.2% a day</span></p></section>')
    # the summary of the page comes first: put the charts right after the "Bottom line" section
    k = next(i for i, b in enumerate(body) if b.startswith('<h2 id="how-to-read-the-tables"'))
    body.insert(k, glance)
    links = "".join(f'<li><a href="#{sid}">{html.escape(t)}</a></li>' for sid, t in toc)
    intro = body.pop(0) if body and body[0].startswith("<p>") else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{TITLE}</title>
<meta name="claude:search" content="{html.escape(SEARCH, quote=True)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono&family=IBM+Plex+Sans:wght@400;500;600&family=Source+Serif+4:opsz,wght@8..60,600&display=swap" rel="stylesheet">
<style>{CSS.replace("GRID", grid)}</style>
</head>
<body>
<div class="shell">
<nav class="toc" aria-label="Contents"><p>Contents</p><ol>{links}</ol></nav>
<main>
<header class="top"><h1>{inline(h1)}</h1>{intro}
<details class="toc-m"><summary>Contents</summary><ol>{links}</ol></details></header>
{"".join(body)}
</main>
</div>
</body>
</html>
"""


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    out = page(open(src, encoding="utf-8").read())
    open(dst, "w", encoding="utf-8").write(out)
    print(dst, len(out), "bytes")
