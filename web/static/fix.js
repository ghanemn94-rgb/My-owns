const T = (ar, en) => document.documentElement.lang === 'en' ? en : ar;
document.getElementById('fix').addEventListener('click', async e => {
  const b = e.target.closest('button.ok');
  if (!b) return;
  const s = b.parentNode.querySelector('select');
  b.disabled = true;
  const r = await fetch(`/m/${document.getElementById('fix').dataset.id}/fix`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ event_id: s.dataset.ev, field: s.dataset.f, old: s.dataset.old, new: s.value }) }).catch(() => null);
  b.disabled = false; b.textContent = r?.ok ? T('مؤكد', 'Confirmed') : T('ما انحفظ، جرب مرة ثانية', 'Not saved. Try again');
});
document.getElementById('fix').addEventListener('change', e => { const b = e.target.parentNode.querySelector('button.ok'); if (b) b.textContent = T('احفظ', 'Save'); });
