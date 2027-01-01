const box = document.getElementById('up'), id = box.dataset.id, pick = [...box.querySelectorAll('input[type=file]')];
const S = { size: 'حجمه {n} قيقا، والحد الحين {m}.', read: 'الجوال ما قدر يقرأ الفيديو. احفظه في الملفات واختره من هناك.', bad: 'ما قبلنا الملف', other: 'هذا مو نفس الملف اللي بديت فيه. اختر الأول، أو ألغ المباراة وابدأ من جديد.', off: 'النت انقطع. نحاول نكمل من نفس المكان.', left: 'باقي {n} د تقريبًا. خل الصفحة مفتوحة.', see: 'نشوف الفيديو...', again: 'الصفحة انقفلت لحالها والرفع وقف. اختر نفس الفيديو ونفس الاختيار، ويكمل من مكانه.', ...JSON.parse(document.getElementById('say')?.textContent || '{}') };
const bar = document.getElementById('bar'), fill = bar.querySelector('i'), msg = document.getElementById('msg'), cut = document.getElementById('cut');
const CHUNK = 4 * 1024 * 1024, wait = ms => new Promise(r => setTimeout(r, ms));
let lock = null, run = 0, on = false;
// وش صار للصفحة وقت الرفع: راحت للخلفية، رجعت، انقفلت، أو سفاري أعاد فتحها لحاله. نكتبه في سجل التطبيق
const tell = e => { try { navigator.sendBeacon(`/m/${id}/trace?e=${e}`); } catch {} };
// الشاشة لو انقفلت وقف الرفع. وضع الطاقة المنخفضة يمنعنا نخليها شغالة، فننبه
const dim = document.getElementById('dim');
const awake = async () => { lock = null; try { lock = await navigator.wakeLock.request('screen'); } catch { tell('dim'); } if (dim) dim.hidden = !!lock; };
const mark = v => { try { v ? sessionStorage.setItem('run-' + id, '1') : sessionStorage.removeItem('run-' + id); } catch {} };
try { if (sessionStorage.getItem('run-' + id)) { tell('crash'); msg.textContent = S.again; bar.hidden = false; } } catch {}
mark(false);
document.addEventListener('visibilitychange', async () => {
  if (!on) return;
  tell(document.hidden ? 'hidden' : 'shown');
  if (!document.hidden) await awake();
});
addEventListener('pagehide', () => { if (on) { tell('left'); mark(false); } });
const lockAll = x => pick.forEach(i => { i.disabled = x; });
const gb = n => (n / 1e9).toFixed(1);
const refuse = j => { msg.textContent = (j.error || S.bad) + (j.need ? ` ${S.size.replace('{n}', gb(j.need)).replace('{m}', gb(j.most))}` : ''); lockAll(false); };
// طلب صغير: يعيد لو النت انقطع، ويرجع الرد مع ok
const ask = async (url, opt) => {
  for (let n = 0; ; n++) {
    try { const r = await fetch(url, opt); return { ok: r.ok, ...await r.json() }; }
    catch { msg.textContent = S.off; await wait(Math.min(30000, 1500 * 2 ** n)); }
  }
};
// نرسل R، وهي أجزاء [من، إلى) من الملف ورا بعض، بداية من off
const send = async (f, R, off, url, again) => {
  const total = R.reduce((s, [a, b]) => s + b - a, 0), t0 = Date.now(), o0 = off;
  let fails = 0;
  on = true; mark(true);
  try {
  while (off < total) {
    let part;
    {       // نرسل القطعة من الملف نفسه بدون ما نحملها في الذاكرة: سفاري يقفل الصفحة لو زادت
      let s = 0, p = off, n = CHUNK; const B = [];
      for (const [a, b] of R) { if (n && p < s + b - a) { const k = Math.min(n, s + b - a - p); B.push(f.slice(a + p - s, a + p - s + k)); p += k; n -= k; } s += b - a; }
      part = B.length === 1 ? B[0] : new Blob(B);
    }
    try {
      const r = await fetch(url(off), { method: 'PUT', body: part }), j = await r.json();
      if (r.ok || (r.status === 409 && 'offset' in j)) { off = j.offset; fails = 0; if (j.done) break; }
      else { refuse(j); return false; }
    } catch {
      try { await part.slice(0, 4096).arrayBuffer(); } catch { tell('read'); msg.textContent = S.read; lockAll(false); return false; }      // الملف نفسه ما ينقرأ، مو النت
      msg.textContent = S.off;
      await wait(Math.min(30000, 1500 * 2 ** fails++));
      if (again) try { off = await again(); } catch {}
      continue;
    }
    const p = Math.round(100 * off / total), left = (Date.now() - t0) / (off - o0) * (total - off) / 60000;
    fill.style.width = p + '%';
    fill.parentNode.setAttribute('aria-valuenow', p);
    msg.textContent = `${p}%` + (left > 0.5 && off > o0 ? ` · ${S.left.replace('{n}', Math.ceil(left))}` : '');
  }
  } finally { on = false; mark(false); }
  lock?.release?.();
  location.reload();
  return true;
};
const start = async () => { lockAll(true); bar.hidden = false; await awake(); };
const whole = async f => {
  await start();
  const key = 'up-' + id, sig = `${f.name}/${f.size}/${f.lastModified}`;
  msg.textContent = '0%';
  const first = await ask(`/m/${id}/offset?total=${f.size}`);
  if (!first.ok) { refuse(first); return; }
  if (first.offset && localStorage.getItem(key) && localStorage.getItem(key) !== sig) { msg.textContent = S.other; lockAll(false); return; }
  try { localStorage.setItem(key, sig); } catch {}
  if (await send(f, [[0, f.size]], first.offset, o => `/m/${id}/chunk?offset=${o}&total=${f.size}`, async () => (await (await fetch(`/m/${id}/offset`)).json()).offset)) try { localStorage.removeItem(key); } catch {}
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
  from.oninput = seek; cut.querySelectorAll('input[name=len]').forEach(i => { i.onchange = show; }); from.value = 0; show();
  go.onclick = async () => {
    cut.hidden = true;
    v.onerror = null; URL.revokeObjectURL(v.src); v.removeAttribute('src'); v.load();       // المعاينة تاخذ ذاكرة، وما نحتاجها وقت الرفع
    if (!len()) { whole(f); return; }
    await start(); msg.textContent = '0%';
    const go2 = () => ask(`/m/${id}/part?start=${from.value}&length=${len() * 60}`, { method: 'POST' }), P = await go2();
    if (!P.ok) { refuse(P); cut.hidden = false; v.hidden = true; return; }
    send(f, P.ranges, P.offset, o => `/m/${id}/piece?offset=${o}`, async () => (await (await fetch(`/m/${id}/part?start=${from.value}&length=${len() * 60}`, { method: 'POST' })).json()).offset);
  };
};
pick.forEach(i => { i.onclick = () => { i.value = ''; }; i.onchange = () => i.files[0] && (cut ? choose : whole)(i.files[0]); });       // نفس الملف مرة ثانية لازم يبدأ من جديد
