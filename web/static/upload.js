const box = document.getElementById('up'), id = box.dataset.id, pick = [...box.querySelectorAll('input[type=file]')];
const S = { size: 'حجمه {n} قيقا، والحد الحين {m}.', read: 'الجوال ما قدر يقرأ الفيديو. احفظه في الملفات واختره من هناك.', bad: 'ما قبلنا الملف', other: 'هذا مو نفس الملف اللي بديت فيه. نبدأ من جديد بهذا الملف؟', net: 'ما نوصل لجهاز الماك الحين. نعيد لحالنا، واللي وصل محفوظ.', offline: 'الجوال مو متصل الحين. نكمل لحالنا أول ما يرجع.', server: 'الماك رد بخطأ ({n}). نعيد لحالنا، واللي وصل محفوظ.', left: 'باقي {n} د تقريبًا. خل الصفحة مفتوحة.', rate: '{a} من {b} قيقا، {s} ميقا بالثانية', saved: 'وصل منه {n}% قبل، ونكمل عليه.', see: 'نشوف الفيديو...', again: 'الصفحة انقفلت لحالها والرفع وقف. اختر نفس الفيديو ونفس الاختيار، ويكمل من مكانه.', ...JSON.parse(document.getElementById('say')?.textContent || '{}') };
const bar = document.getElementById('bar'), fill = bar.querySelector('i'), msg = document.getElementById('msg'), cut = document.getElementById('cut');
const LANES = 4, QUIET = 20000, wait = ms => new Promise(r => setTimeout(r, ms));
let lock = null, run = 0, on = false; const live = new Set();
// وش صار للصفحة وقت الرفع: راحت للخلفية، رجعت، انقفلت، أو سفاري أعاد فتحها لحاله. نكتبه في سجل التطبيق
const tell = (e, n = 0) => { try { navigator.sendBeacon(`/m/${id}/trace?e=${e}&n=${Math.round(n * 10) / 10}`); } catch {} };
// الشاشة لو انقفلت وقف الرفع. وضع الطاقة المنخفضة يمنعنا نخليها شغالة، فننبه
const dim = document.getElementById('dim');
const awake = async () => { lock = null; try { lock = await navigator.wakeLock.request('screen'); } catch { tell('dim'); } if (dim) dim.hidden = !!lock; };
const mark = v => { try { v ? sessionStorage.setItem('run-' + id, '1') : sessionStorage.removeItem('run-' + id); } catch {} };
try { if (sessionStorage.getItem('run-' + id)) { tell('crash'); msg.textContent = S.again; bar.hidden = false; } } catch {}
mark(false);
document.addEventListener('visibilitychange', async () => {
  if (!on) return;
  tell(document.hidden ? 'hidden' : 'shown');
  if (!document.hidden) { live.forEach(x => x.abort()); await awake(); }      // الاتصالات اللي قبل الخلفية غالبًا ميتة، فنفتح جديدة
});
addEventListener('pagehide', () => { if (on) { tell('left'); mark(false); } });
const lockAll = x => pick.forEach(i => { i.disabled = x; });
const gb = n => (n / 1e9).toFixed(1);
const refuse = j => { msg.textContent = (j.error || S.bad) + (j.need ? ` ${S.size.replace('{n}', gb(j.need)).replace('{m}', gb(j.most))}` : ''); lockAll(false); };
// سبب التعثر الحقيقي، ونقوله بس لو طال
const why = (k, n) => k === 'server' ? S.server.replace('{n}', n) : navigator.onLine === false ? S.offline : S.net;
// طلب صغير يعيد نفسه، ويرجع الرد مع ok
const ask = async (url, opt = {}) => {
  for (let n = 0; ; n++) {
    let k = 'net', code = 0;
    try {
      const r = await fetch(url, { ...opt, signal: AbortSignal.timeout?.(QUIET + (opt.body?.byteLength || 0) / 50) });
      code = r.status;
      if (code < 500) return { ok: r.ok, ...await r.json() };
      k = 'server';
    } catch { if (code) k = 'server'; }
    if (n > 2) msg.textContent = why(k, code);
    await wait(Math.min(5000, 400 * 2 ** n));
  }
};
// قطعة وحدة. لو سكت الاتصال 20 ثانية نقفله ونعيد، بدل ما ننتظره للأبد
const put = (url, body, moved) => new Promise(done => {
  const x = new XMLHttpRequest(); let t, k = 'net', was = 0;
  const poke = () => { clearTimeout(t); t = setTimeout(() => { k = 'stall'; x.abort(); }, QUIET); };
  x.open('PUT', url);
  x.upload.onprogress = e => { poke(); moved(e.loaded - was); was = e.loaded; };
  x.onloadend = () => {
    clearTimeout(t); live.delete(x);
    let j = null; try { j = JSON.parse(x.responseText); } catch {}
    const ok = x.status === 200 && !!j;
    if (!ok) moved(-was);
    done({ ok, j, code: x.status, k: x.status ? 'server' : k });
  };
  live.add(x); poke(); x.send(body);
});
// نرسل القطع الناقصة، 4 مع بعض. open يرجع القطع الناقصة من الماك. R: أجزاء [من، إلى) من الملف ورا بعض
const send = async (f, P, open) => {
  const R = P.ranges, total = P.total, size = P.piece;
  const len = i => Math.min(size, total - i * size);
  const cutOf = i => {        // من الملف نفسه بدون ما نحمله في الذاكرة: سفاري يقفل الصفحة لو زادت
    let s = 0, p = i * size, n = len(i); const B = [];
    for (const [a, b] of R) { if (n && p < s + b - a) { const k = Math.min(n, s + b - a - p); B.push(f.slice(a + p - s, a + p - s + k)); p += k; n -= k; } s += b - a; }
    return B.length === 1 ? B[0] : new Blob(B);
  };
  let todo = P.todo, have = total - todo.reduce((s, i) => s + len(i), 0), fly = 0, end = '', last = Date.now(), bad = null, lanes = LANES, good = 0;
  const marks = [[Date.now(), have]];
  const show = () => {
    const now = Date.now(), at = have + Math.max(0, fly), p = Math.min(99, Math.floor(100 * at / total));
    marks.push([now, at]); while (marks.length > 2 && now - marks[0][0] > 30000) marks.shift();
    fill.style.width = p + '%'; fill.parentNode.setAttribute('aria-valuenow', p);
    if (bad && now - last > 12000) { msg.textContent = `${p}% · ${why(bad.k, bad.code)}`; return; }
    const v = (at - marks[0][1]) / Math.max(1, now - marks[0][0]) * 1000, left = (total - at) / v / 60;
    msg.textContent = `${p}% · ${S.rate.replace('{a}', gb(at)).replace('{b}', gb(total)).replace('{s}', (Math.max(0, v) / 1e6).toFixed(1))}` + (now - marks[0][0] > 4000 && left > 0.5 && left < 600 ? ` · ${S.left.replace('{n}', Math.ceil(left))}` : '');
  };
  const lane = async me => {
    let tries = 0;
    while (!end) {
      if (me >= lanes) { await wait(500); if (!todo.length) return; continue; }        // اتصال متعثر: نقلل العدد لين يرجع
      const i = todo.shift();
      if (i === undefined) return;
      const body = cutOf(i); let mine = 0;
      const r = await put(`/m/${id}/piece?i=${i}`, body, n => { mine += n; fly += n; });
      if (r.ok) {
        fly -= mine; have += len(i); tries = 0;
        if (bad && Date.now() - last > 5000) { tell(bad.k, bad.code); tell('back', (Date.now() - last) / 1000); }
        last = Date.now(); bad = null;
        if (++good % 20 === 0 && lanes < LANES) lanes++;
        if (r.j.done) end = 'done';
        continue;
      }
      todo.unshift(i);
      if (end) return;
      if (r.code === 409 && r.j?.again) { end = 'again'; return; }
      if (r.code >= 400 && r.code < 500 && r.code !== 408 && r.code !== 429) { refuse(r.j || { error: S.server.replace('{n}', r.code) }); end = 'bad'; return; }
      if (!r.code) { try { await body.slice(0, 4096).arrayBuffer(); } catch { if (!document.hidden) { tell('read'); msg.textContent = S.read; lockAll(false); end = 'bad'; return; } } }      // الملف نفسه ما ينقرأ، مو الاتصال
      if (!document.hidden) { bad = r; tell(r.k, r.code); lanes = Math.max(1, lanes - 1); }
      await wait(document.hidden ? 1000 : Math.min(4000, 200 * 2 ** tries++));
    }
  };
  on = true; mark(true); tell('start', 100 * have / total);
  const t0 = Date.now(), h0 = have, tick = setInterval(show, 700), log = setInterval(() => tell('speed', (have - h0) / (Date.now() - t0) / 1000), 60000);
  show();
  try {
    await Promise.all([...Array(LANES)].map((_, i) => lane(i)));
  } finally { clearInterval(tick); clearInterval(log); on = false; mark(false); if (end) live.forEach(x => x.abort()); }
  if (end === 'bad') { lock?.release?.(); return; }
  if (end !== 'done') {       // ما وصلنا تأكيد الاكتمال: نسأل الماك وش ناقص
    const Q = await open();
    if (Q.ok && Q.todo.length) return send(f, Q, open);
    if (!Q.ok && !Q.done) { refuse(Q); return; }
  }
  lock?.release?.();
  location.reload();
};
const start = async () => { lockAll(true); bar.hidden = false; await awake(); };
const whole = async f => {
  await start();
  msg.textContent = '0%';
  let head; try { head = await f.slice(0, 256 * 1024).arrayBuffer(); } catch { tell('read'); msg.textContent = S.read; lockAll(false); return; }
  const open = (fresh = '') => ask(`/m/${id}/begin?size=${f.size}${fresh}`, { method: 'POST', body: head });
  let P = await open();
  if (P.other && confirm(S.other)) P = await open('&fresh=true');
  if (!P.ok) { refuse(P); return; }
  await send(f, P, open);
};
// وين الفهرس (moov) في الملف؟ نقرا رؤوس الصناديق بس
const find = async f => {
  for (let at = 0, i = 0; at + 16 <= f.size && i < 64; i++) {
    const d = new DataView(await f.slice(at, at + 16).arrayBuffer());
    let n = d.getUint32(0); const k = String.fromCharCode(...new Uint8Array(d.buffer, 4, 4));
    if (n === 1) n = Number(d.getBigUint64(8)); else if (n === 0) n = f.size - at;
    if (n < 8) return null;
    if (k === 'moov') return n <= 96 * 2 ** 20 && at + n <= f.size ? [at, n] : null;
    at += n;
  }
  return null;
};
const clock = s => { s = Math.round(s); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60); return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s % 60).padStart(2, '0'); };
const choose = async f => {
  const me = ++run;
  lockAll(true); bar.hidden = false; cut.hidden = true; msg.textContent = S.see;
  let q = null, at = null;
  try { at = await find(f); } catch { msg.textContent = S.read; lockAll(false); return; }
  if (at) { try { const b = await f.slice(at[0], at[0] + at[1]).arrayBuffer(); q = await ask(`/m/${id}/index?size=${f.size}&at=${at[0]}`, { method: 'POST', body: b }); } catch { q = null; } }
  lockAll(false);
  if (me !== run) return;
  if (!q?.ok || q.seconds < 660) { whole(f); return; }         // أقل من 11 دقيقة: ما يحتاج قص
  msg.textContent = ''; bar.hidden = true; cut.hidden = false;
  const from = document.getElementById('from'), out = document.getElementById('fromt'), v = cut.querySelector('video'), go = document.getElementById('send'), how = document.getElementById('how');
  const len = () => +cut.querySelector('input[name=len]:checked').value;
  const show = () => {
    const L = len(), n = L ? Math.min(L * 60, q.seconds) : q.seconds;
    document.getElementById('fromrow').hidden = !L;
    from.max = Math.max(0, Math.floor(q.seconds - n)); if (+from.value > +from.max) from.value = from.max;
    out.textContent = `${clock(from.value)} - ${clock(+from.value + n)}`;
    how.textContent = S.how.replace('{n}', gb(f.size * n / q.seconds)).replace('{m}', gb(f.size));
  };
  let t; const seek = () => { show(); clearTimeout(t); t = setTimeout(() => { try { v.currentTime = +from.value; } catch {} }, 200); };
  if (v.src) URL.revokeObjectURL(v.src);
  v.hidden = false; v.onerror = () => { v.hidden = true; }; v.src = URL.createObjectURL(f);
  from.oninput = seek; cut.querySelectorAll('input[name=len]').forEach(i => { i.onchange = show; }); from.value = 0;
  if (q.saved) {       // بدأ قبل: نرجع اختياره
    const L = q.cut ? Math.round((q.cut[1] - q.cut[0]) / 60) : 0, r = cut.querySelector(`input[name=len][value="${L}"]`);
    if (r) { r.checked = true; show(); from.value = q.cut ? q.cut[0] : 0; }
    msg.textContent = S.saved.replace('{n}', q.saved); bar.hidden = false;
  }
  show();
  go.onclick = async () => {
    cut.hidden = true;
    v.onerror = null; URL.revokeObjectURL(v.src); v.removeAttribute('src'); v.load();       // المعاينة تاخذ ذاكرة، وما نحتاجها وقت الرفع
    if (!len()) { whole(f); return; }
    await start(); msg.textContent = '0%';
    const q2 = `/m/${id}/part?start=${from.value}&length=${len() * 60}`, open = () => ask(q2, { method: 'POST' }), P = await open();
    if (!P.ok) { refuse(P); cut.hidden = false; v.hidden = true; return; }
    await send(f, P, open);
  };
};
pick.forEach(i => { i.onclick = () => { i.value = ''; }; i.onchange = () => i.files[0] && (cut ? choose : whole)(i.files[0]); });       // نفس الملف مرة ثانية لازم يبدأ من جديد
// فيديو وصل الماك من برا الصفحة (AirDrop وغيره): يطلع هنا لحاله
const inbox = document.getElementById('inbox');
if (inbox) {
  const look = async () => {
    if (!on && !document.hidden) try {
      const L = await (await fetch(`/m/${id}/inbox`)).json(), ul = inbox.querySelector('div');
      inbox.hidden = !L.length;
      ul.replaceChildren(...L.map(v => { const b = document.createElement('button'); b.className = 'btn hot wide'; b.name = 'file'; b.value = v.id; b.textContent = `${v.name} · ${v.gb} GB`; return b; }));
    } catch {}
    setTimeout(look, 6000);
  };
  look();
}
