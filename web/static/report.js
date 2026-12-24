const d = document.getElementById('vd'), v = d.querySelector('video');
let stop = 0;
document.addEventListener('click', e => {
  const b = e.target.closest('button.t');
  if (!b) return;
  if (!v.src) v.src = v.dataset.src;
  stop = +b.dataset.t1;
  const go = () => { v.currentTime = +b.dataset.t0; v.play().catch(() => {}); };
  v.readyState ? go() : v.addEventListener('loadedmetadata', go, { once: true });
  if (!v.readyState) v.load();
  d.showModal();
});
v.addEventListener('timeupdate', () => { if (stop && v.currentTime >= stop) { v.pause(); stop = 0; } });
d.querySelector('button').onclick = () => d.close();
d.addEventListener('close', () => v.pause());
const tip = document.getElementById('tip');
document.querySelectorAll('.hm').forEach(s => {
  const show = e => {
    const t = e.target.dataset && e.target.dataset.tip;
    tip.hidden = !t;
    if (t) { tip.textContent = t; tip.style.left = Math.min(e.clientX + 10, innerWidth - 170) + 'px'; tip.style.top = e.clientY - 40 + 'px'; }
  };
  s.addEventListener('pointermove', show); s.addEventListener('pointerdown', show); s.addEventListener('pointerleave', () => tip.hidden = true);
});
const watch = document.getElementById('watch');
if (watch) watch.onchange = async () => {
  const m = document.getElementById('wmsg'), b = new FormData();
  if (!watch.files[0]) return;
  b.append('file', watch.files[0]);
  watch.disabled = true; m.textContent = 'نزامن الساعة مع الفيديو...';
  const r = await fetch(watch.dataset.url, { method: 'POST', body: b }).catch(() => null), j = r && await r.json().catch(() => ({}));
  watch.disabled = false;
  if (r?.ok) { m.textContent = `طابقنا ${j.strokes} ضربة. نعيد التحليل...`; setTimeout(() => location.reload(), 1500); }
  else m.textContent = j?.error || 'ما وصل الملف. جرب مرة ثانية.';
};
