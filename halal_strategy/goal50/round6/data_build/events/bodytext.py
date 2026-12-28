# article body (JSON node tree or HTML) -> plain text
import json,re,html,os
B=os.path.dirname(os.path.abspath(__file__))
def walk(n,o):
    if isinstance(n,list):
        for x in n: walk(x,o)
    elif isinstance(n,dict):
        if n.get('node')=='text' or 'text' in n and not n.get('child'): o.append(str(n.get('text','')))
        walk(n.get('child',[]),o)
        if n.get('tag') in('p','li','br','div','h1','h2','h3','h4','tr','ul','ol'): o.append('\n')
        elif n.get('tag') in('td','th'): o.append(' | ')
def text(code):
    f=f'{B}/detail/{code}.json'
    if not os.path.exists(f): return None
    d=json.load(open(f))
    if not d or not d.get('body'): return ''
    b=d['body']
    try:
        o=[]; walk(json.loads(b),o); t=''.join(o)
    except Exception:
        t=re.sub(r'<br ?/?>|</p>|</li>|</tr>|</div>|</h\d>','\n',b); t=re.sub(r'</t[dh]>',' | ',t); t=re.sub(r'<[^>]+>','',t)
    t=html.unescape(t).replace('\xa0',' ')
    return re.sub(r'\n\s*\n+','\n',re.sub(r'[ \t]+',' ',t)).strip()
