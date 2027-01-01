const box = document.getElementById('up'), id = box.dataset.id, pick = [...box.querySelectorAll('input[type=file]')];
const S = { bad: 'ما قبلنا الملف', other: 'هذا مو نفس الملف اللي بديت فيه. اختر الأول، أو ألغ المباراة وابدأ من جديد.', off: 'النت انقطع. نحاول نكمل من نفس المكان.', left: 'باقي {n} د تقريبًا. خل الصفحة مفتوحة.', ...JSON.parse(document.getElementById('say')?.textContent || '{}') };
const bar = document.getElementById('bar'), fill = bar.querySelector('i'), msg = document.getElementById('msg');
const CHUNK = 8 * 1024 * 1024, wait = ms => new Promise(r => setTimeout(r, ms));
let lock = null;
const lockAll = x => pick.forEach(i => { i.disabled = x; });
const upload = async inp => {
  const f = inp.files[0];
  if (!f) return;
  lockAll(true); bar.hidden = false;
  try { lock = await navigator.wakeLock?.request('screen'); } catch {}
  const key = 'up-' + id, sig = `${f.name}/${f.size}/${f.lastModified}`;
  msg.textContent = '0%';
  let first;
  for (let n = 0; !first; n++) {
    try { const r = await fetch(`/m/${id}/offset?total=${f.size}`); first = { ok: r.ok, ...await r.json() }; }
    catch { msg.textContent = S.off; await wait(Math.min(30000, 1500 * 2 ** n)); }
  }
  if (!first.ok) { msg.textContent = first.error || S.bad; lockAll(false); return; }
  let off = first.offset, fails = 0;
  if (off && localStorage.getItem(key) && localStorage.getItem(key) !== sig) {
    msg.textContent = S.other;
    lockAll(false); return;
  }
  try { localStorage.setItem(key, sig); } catch {}
  const t0 = Date.now(), o0 = off;
  while (off < f.size) {
    try {
      const r = await fetch(`/m/${id}/chunk?offset=${off}&total=${f.size}`, { method: 'PUT', body: f.slice(off, off + CHUNK) });
      const j = await r.json();
      if (r.ok || (r.status === 409 && 'offset' in j)) { off = j.offset; fails = 0; if (j.done) break; }
      else { msg.textContent = j.error || S.bad; lockAll(false); return; }
    } catch {
      msg.textContent = S.off;
      await wait(Math.min(30000, 1500 * 2 ** fails++));
      try { off = (await (await fetch(`/m/${id}/offset`)).json()).offset; } catch {}
      continue;
    }
    const p = Math.round(100 * off / f.size), left = (Date.now() - t0) / (off - o0) * (f.size - off) / 60000;
    fill.style.width = p + '%';
    fill.parentNode.setAttribute('aria-valuenow', p);
    msg.textContent = `${p}%` + (left > 0.5 ? ` · ${S.left.replace('{n}', Math.ceil(left))}` : '');
  }
  try { localStorage.removeItem(key); } catch {}
  lock?.release?.();
  location.reload();
};
pick.forEach(i => { i.onclick = () => { i.value = ''; }; i.onchange = () => upload(i); });       // نفس الملف مرة ثانية لازم يبدأ من جديد
