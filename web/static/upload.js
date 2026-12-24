const box = document.getElementById('up'), id = box.dataset.id, inp = document.getElementById('file');
const bar = document.getElementById('bar'), fill = bar.querySelector('i'), msg = document.getElementById('msg');
const CHUNK = 8 * 1024 * 1024, wait = ms => new Promise(r => setTimeout(r, ms));
let lock = null;
inp.onchange = async () => {
  const f = inp.files[0];
  if (!f) return;
  inp.disabled = true; bar.hidden = false;
  try { lock = await navigator.wakeLock?.request('screen'); } catch {}
  const key = 'up-' + id, sig = `${f.name}/${f.size}/${f.lastModified}`;
  let off = (await (await fetch(`/m/${id}/offset`)).json()).offset, fails = 0;
  if (off && localStorage.getItem(key) && localStorage.getItem(key) !== sig) {
    msg.textContent = 'هذا مو نفس الملف اللي بديت فيه. اختر الأول، أو ألغ المباراة وابدأ من جديد.';
    inp.disabled = false; return;
  }
  try { localStorage.setItem(key, sig); } catch {}
  const t0 = Date.now(), o0 = off;
  while (off < f.size) {
    try {
      const r = await fetch(`/m/${id}/chunk?offset=${off}&total=${f.size}`, { method: 'PUT', body: f.slice(off, off + CHUNK) });
      const j = await r.json();
      if (r.ok || (r.status === 409 && 'offset' in j)) { off = j.offset; fails = 0; if (j.done) break; }
      else { msg.textContent = j.error || 'ما قبلنا الملف'; inp.disabled = false; return; }
    } catch {
      msg.textContent = 'النت انقطع. نحاول نكمل من نفس المكان.';
      await wait(Math.min(30000, 1500 * 2 ** fails++));
      try { off = (await (await fetch(`/m/${id}/offset`)).json()).offset; } catch {}
      continue;
    }
    const p = Math.round(100 * off / f.size), left = (Date.now() - t0) / (off - o0) * (f.size - off) / 60000;
    fill.style.width = p + '%';
    fill.parentNode.setAttribute('aria-valuenow', p);
    msg.textContent = `${p}%` + (left > 0.5 ? ` · باقي ${Math.ceil(left)} د تقريبًا. خل الصفحة مفتوحة.` : '');
  }
  try { localStorage.removeItem(key); } catch {}
  lock?.release?.();
  location.reload();
};
