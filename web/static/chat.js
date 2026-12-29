// محادثة الكوتش. في التطبيق يرد السيرفر، وفي الرابط الخاص (tools/link) ترد الصفحة اللي فوق التقرير
document.addEventListener('DOMContentLoaded', () => {
  const D = document.querySelector('#chat');
  if (!D) return;
  const T = (ar, en) => document.documentElement.lang === 'en' ? en : ar;
  const $ = q => D.querySelector(q), C = JSON.parse(document.querySelector('#cdata').textContent), url = D.dataset.url, link = !url && window.name === 'grow';
  const log = $('.log'), form = $('form'), box = $('input'), go = $('.go'), fresh = $('.new'), open = [...document.querySelectorAll('[data-chat]')];
  const key = 'padel-chat:' + (document.body.dataset.mid || location.pathname.split('/r/').pop());
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };
  class Say extends Error {}
  let turns = [], busy = null, n = 0;
  try { turns = (JSON.parse(localStorage.getItem(key)) || []).filter(t => typeof t?.content === 'string'); if (turns.length % 2) turns = []; } catch { /* أول مرة */ }
  const keep = () => { try { localStorage.setItem(key, JSON.stringify(turns.slice(-40))); } catch { /* التخزين مقفل: تبقى لين تقفل الصفحة */ } };

  // الرد: كلام، وتحت كل فقرة أزرار اللحظات اللي ذكرها. المعرّف اللي ما نقدر نفتحه ما يبان
  const ID = /[rs]\d{5,7}/g, TAG = /\s*[[(]?\s*[rs]\d{5,7}(?:\s*[,،]\s*[rs]\d{5,7})*\s*[\])]?/g, NUM = /\d+(?:[.:]\d+)*/g;
  const latin = s => s.replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).replace(/٫/g, '.');
  const paint = (to, text, live) => {
    if (live) text = text.replace(/\[[^\]]*$/, '');
    const used = new Set();
    to.replaceChildren(...text.split('\n').filter(x => x.trim()).flatMap(x => {
      const ids = [...new Set(x.match(ID) || [])].filter(i => C.at[i] && !used.has(i)), p = el('p', '', x.replace(TAG, '').replace(/\*\*|^#+\s*/g, '').trim()), row = el('span', 'evs');
      ids.forEach(i => { used.add(i); const [a, b, at] = C.at[i], t = el('button', 't'); t.type = 'button'; t.dataset.t0 = a; t.dataset.t1 = b; t.append(D.querySelector('template').content.cloneNode(true), T(`شوفها ${at}`, `See it ${at}`)); row.append(t); });
      return [p, row].filter(e => e.childNodes.length);
    }));
    const known = new Set([...C.nums, ...turns.filter(t => t.role === 'user').flatMap(t => latin(t.content).match(NUM) || [])]);
    if (!live && (latin(text.replace(TAG, '')).match(NUM) || []).some(x => !known.has(x) && !(+x <= 5))) to.append(el('small', '', T('فيه رقم هنا مو من تقريرك، لا تعتمد عليه.', 'A number here is not from your report. Do not rely on it.')));
  };
  const add = (role, text) => { const m = el('div', role === 'user' ? 'me' : 'him'); role === 'user' ? m.textContent = text : text && paint(m, text); log.append(m); return m; };
  const down = () => { log.scrollTop = log.scrollHeight; };
  const draw = () => {
    D.classList.toggle('on', !!turns.length); fresh.hidden = !turns.length;
    log.replaceChildren();
    if (turns.length) return turns.forEach(t => add(t.role, t.content)), down();
    const list = el('div', 'start');
    C.ask.forEach(q => { const b = el('button', 'btn', q); b.type = 'button'; b.onclick = () => send(q); list.append(b); });
    log.append(el('p', 'hi', T('هلا! اسألني أي شيء عن مباراتك.', 'Hi! Ask me anything about your match.')), list);
  };

  const app = async (t, signal) => {
    const r = await fetch(url + '/ask', { method: 'POST', signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ turns: t }) }), j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Say(j.error || T('ما قدرت أجاوب. جرب مرة ثانية.', 'I could not answer. Try again.'));
    return j.text;
  };
  const above = (t, signal, on) => new Promise((ok, no) => {
    const id = ++n, end = f => x => { removeEventListener('message', hear); f(x); };
    const hear = e => {
      const c = e.source === parent && e.data?.chat;
      if (!c || c.id !== id) return;
      if (c.off) open.forEach(b => b.hidden = true);
      c.error ? end(no)(new Say(c.error)) : c.done ? end(ok)(c.text) : on(c.text);
    };
    addEventListener('message', hear);
    signal.addEventListener('abort', () => { parent.postMessage({ chat: { stop: id } }, '*'); end(no)(signal.reason); });
    parent.postMessage({ chat: { id, turns: [{ role: 'user', content: `${C.rules}\n\n${C.sep} ${t[0].content}` }, ...t.slice(1)] } }, '*');
  });

  const send = async q => {
    q = q.trim();
    if (!q || busy) return;
    const ac = busy = new AbortController();
    if (!turns.length) { log.replaceChildren(); D.classList.add('on'); }
    D.querySelector('.err')?.remove();
    turns.push({ role: 'user', content: q }); box.value = '';
    const mine = add('user', q), his = add('him'), wait = el('p', 'think', T('يفكر…', 'Thinking…'));
    his.append(wait); go.classList.add('stop'); go.ariaLabel = T('وقّف', 'Stop'); fresh.hidden = true; down();
    let t = turns, got = '';
    while (t.length > C.most) t = t.slice(2);
    try { got = await (link ? above : app)(t, ac.signal, x => { if (!x) return; const near = log.scrollHeight - log.scrollTop - log.clientHeight < 80; got = x; paint(his, x, true); if (near) down(); }); }
    catch (e) {
      if (!ac.signal.aborted || !got) {       // ما وصل رد: السؤال يرجع لمكانه عشان ما تكتبه مرة ثانية
        turns.pop(); mine.remove(); his.remove(); box.value = q; got = '';
        if (!turns.length) draw();
        if (!ac.signal.aborted) log.append(el('p', 'err', e instanceof Say ? e.message : T('ما وصل السؤال. تأكد من النت وجرب مرة ثانية.', 'Your question did not arrive. Check the connection and try again.')));
      }
    }
    busy = null; go.classList.remove('stop'); go.ariaLabel = T('أرسل', 'Send');
    if (got) { turns.push({ role: 'assistant', content: got }); paint(his, got); keep(); }
    fresh.hidden = !turns.length; down();
  };

  form.onsubmit = e => { e.preventDefault(); busy ? busy.abort() : send(box.value); };
  fresh.onclick = () => { turns = []; keep(); draw(); };
  $('.x').onclick = () => D.close();
  D.addEventListener('close', () => busy?.abort());
  open.forEach(b => b.onclick = () => { D.showModal(); if (!busy) draw(); if (matchMedia('(pointer:fine)').matches) box.focus(); if (b.dataset.q) send(b.dataset.q); });
  if (link) {      // الزر ما يطلع إلا إذا الصفحة اللي فوق تقدر ترد
    addEventListener('message', e => { if (e.source === parent && e.data?.chat?.ready) open.forEach(b => b.hidden = false); });
    parent.postMessage({ chat: { hello: true } }, '*');
  }
});
