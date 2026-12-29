// محادثة الكوتش على كل التاريخ. المحادثة محفوظة في السيرفر، فهنا نرسل السؤال ونعرض الرد
const box = document.getElementById('talk'), form = document.getElementById('say');
const el = (c, t, tag = 'div') => { const e = document.createElement(tag); e.className = c; if (t) e.textContent = t; e.dir = 'auto'; return e; };
if (form) {
  const inp = form.q, btn = form.querySelector('button');
  const send = async q => {
    if (!(q = q.trim()) || btn.disabled) return;
    document.querySelector('.asks')?.remove(); box.querySelector('.err')?.remove();
    const me = el('me', q), him = el('him', box.dataset.wait); box.append(me, him); inp.value = ''; btn.disabled = true; him.scrollIntoView({ block: 'nearest' });
    const f = new FormData(); f.set('q', q);
    const r = await fetch(box.dataset.url, { method: 'POST', body: f }).catch(() => null), j = r && await r.json().catch(() => ({}));
    btn.disabled = false;
    if (!r?.ok) { me.remove(); him.remove(); inp.value = q; box.append(el('err', j?.error || box.dataset.fail, 'p')); return; }
    him.replaceChildren(...j.parts.map(p => { if (p.lib) { const a = el('t', box.dataset.lib, 'a'); a.href = `/library/${encodeURIComponent(p.lib)}`; return a; } if (!p.clip) return el('tx', p.text, 'span'); const a = el('t', `${box.dataset.clip} ${p.n}`, 'a'); a.href = `/c/${p.clip}`; return a; }));
    if (j.odd) him.append(el('mut', box.dataset.odd, 'small'));
    him.scrollIntoView({ block: 'nearest' });
  };
  form.onsubmit = e => { e.preventDefault(); send(inp.value); };
  document.querySelectorAll('.asks button').forEach(b => b.onclick = () => send(b.textContent));
  box.lastElementChild?.scrollIntoView({ block: 'nearest' });
}
