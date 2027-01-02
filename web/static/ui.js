document.addEventListener('submit', e => { const q = e.target.dataset.confirm; if (q && !confirm(q)) e.preventDefault(); });
const job = document.getElementById('job');
if (job) {
  const bar = job.querySelector('i'), st = document.getElementById('stage'), pct = document.getElementById('pct');
  const poll = async () => {
    try {
      const s = await (await fetch(`/m/${job.dataset.id}/status`)).json();
      if (['done', 'setup', 'failed', 'uploading'].includes(s.status) || s.error) return location.replace(`/m/${job.dataset.id}`);
      const p = Math.round(100 * s.progress);
      bar.style.width = pct.textContent = p + '%';
      bar.parentNode.setAttribute('aria-valuenow', p);
      st.textContent = s.say ?? s.stage;
    } catch { st.textContent = document.documentElement.lang === 'en' ? 'No connection. Trying again.' : 'النت مقطوع. نحاول مرة ثانية.'; }
    setTimeout(poll, 2500);
  };
  poll();
}
// سؤال يد الساعة يطلع بس إذا كنت لابس ساعة
const wrist = document.querySelector('input[name=watch_wrist]')?.closest('fieldset');
if (wrist) {
  const sync = () => {
    wrist.hidden = (document.querySelector('input[name=watch_type]:checked')?.value ?? 'none') === 'none';
    if (wrist.hidden) wrist.querySelectorAll('input').forEach(i => i.checked = false);
  };
  document.querySelectorAll('input[name=watch_type]').forEach(i => i.addEventListener('change', sync));
  sync();
}
// رابط لسطر مقفول يفتحه
document.querySelectorAll('a[href^="#"]').forEach(a => a.addEventListener('click', () => { const e = document.getElementById(a.hash.slice(1)); if (e?.tagName === 'DETAILS') e.open = true; }));
