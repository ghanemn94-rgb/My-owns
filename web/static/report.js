// داخل الرابط الخاص (tools/link): الشريط اللي فوق منه، وروابط برا تنفتح منه
if (window.name === 'grow') {
  document.documentElement.classList.add('in');
  document.addEventListener('click', e => { const l = e.target.closest('a[href^="https:"]'); if (l) { e.preventDefault(); parent.postMessage({ open: l.href }, '*'); } });
  addEventListener('error', async e => {      // جوال ما قبل الفيديو من الرابط مباشرة: نجيبه كامل ونشغله
    const v = e.target, u = v.currentSrc || v.src;
    if (v.tagName !== 'VIDEO' || v.dataset.whole || !u || u.startsWith('blob:')) return;
    v.dataset.whole = 1;
    try { const r = await fetch(u); if (r.ok) { v.src = URL.createObjectURL(await r.blob()); if (v.closest('dialog[open]')) v.play().catch(() => {}); } } catch { /* النت مقطوع */ }
  }, true);
  let y = 0, bar = 'top';      // الشريط فوق صورة الكوتش. يختفي وأنت نازل، ويرجع لما تطلع
  addEventListener('scroll', () => { const n = scrollY < 24 ? 'top' : Math.abs(scrollY - y) < 8 ? bar : scrollY > y ? 'off' : 'on'; if (Math.abs(scrollY - y) >= 8) y = scrollY; if (n !== bar) parent.postMessage({ bar: bar = n }, '*'); }, { passive: true });
  new MutationObserver(() => parent.postMessage({ bar: document.querySelector('dialog[open]') ? 'off' : bar }, '*')).observe(document, { subtree: true, attributeFilter: ['open'] });      // وما يغطي على الفيديو
  document.addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b) parent.postMessage({ go: b.dataset.go }, '*'); });
  addEventListener('message', e => { if (e.source === parent && e.data === 'pause') document.querySelectorAll('video').forEach(v => v.pause()); });
}
document.addEventListener('DOMContentLoaded', () => {
  const $ = (q, r = document) => r.querySelector(q), $$ = (q, r = document) => [...r.querySelectorAll(q)];
  const T = (ar, en) => document.documentElement.lang === 'en' ? en : ar, ltr = T(1, -1);      // ltr: الاتجاه ينعكس بالإنجليزي
  const press = (list, on) => list.forEach(b => b.setAttribute('aria-pressed', b === on));
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // تشغيل مباراتك من لحظة معينة
  const d = $('#vd'), v = $('video', d);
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
  $('button', d).onclick = () => d.close();
  d.addEventListener('close', () => v.pause());

  // الكوتش
  const co = $('#coach');
  if (co) {
    const cd = $('#cd'), cv = $('video', cd), pc = $('.pc', co);
    const show = s => { co.dataset.state = s; $$('[data-on]', co).forEach(x => x.hidden = x.dataset.on !== (s === 'failed' ? 'none' : s)); };
    $('.play', co).onclick = e => { e.preventDefault(); if (!cv.src) cv.src = e.currentTarget.dataset.v || e.currentTarget.href; cd.showModal(); cv.currentTime = 0; cv.play().catch(() => {}); };
    $('button', cd).onclick = () => cd.close();
    cd.addEventListener('close', () => cv.pause());
    cv.addEventListener('ended', () => { if (document.fullscreenElement) document.exitFullscreen(); cd.close(); $('.play b', co).textContent = T('اسمعه مرة ثانية', 'Hear it again'); });
    const poll = async () => {
      try {
        const s = await (await fetch(co.dataset.url + '/status')).json();
        if (s.state === 'ready') $('.play', co).href = `${co.dataset.url}?v=${s.v}`;
        if (s.state !== 'working') { if (s.state !== 'ready') location.reload(); return show(s.state); }
        if (s.progress) pc.textContent = T(`خلصنا ${Math.round(100 * s.progress)}%، وكمل تقريرك`, `${Math.round(100 * s.progress)}% done. Keep reading`);
      } catch { /* النت مقطوع، نحاول بعد شوي */ }
      setTimeout(poll, 3000);
    };
    if (co.dataset.state === 'working') poll();
    const a = $('.cshare', cd);
    if (a) a.onclick = async e => {
      const probe = new File([''], 'padel-coach.mp4', { type: 'video/mp4' });
      if (!navigator.canShare?.({ files: [probe] })) return;     // المتصفح ما يشارك ملفات: ينزل عادي
      e.preventDefault();
      try { await navigator.share({ files: [new File([await (await fetch(a.href)).blob()], probe.name, { type: probe.type })] }); }
      catch (x) { if (x.name !== 'AbortError') location.href = a.href; }
    };
  }

  // المقاطع
  const strip = $('.clips');
  $$('[data-turn]').forEach(b => b.onclick = () => strip.scrollBy({ left: b.dataset.turn * ltr * strip.clientWidth * .6, behavior: calm ? 'auto' : 'smooth' }));

  // نقطة بنقطة
  const bars = $$('.fly.live .b'), P = $('#point');
  if (P && bars.length) {
    const pick = (i, focus) => {
      const b = bars[Math.max(0, Math.min(bars.length - 1, i))], x = b.dataset, go = $('.t', P);
      press(bars, b);
      bars.forEach(q => q.tabIndex = q === b ? 0 : -1);
      P.i = bars.indexOf(b);
      $('b', P).textContent = `${T('نقطة', 'Point')} ${x.n}${x.res ? ': ' + x.res : ''}`;
      $('p', P).textContent = T(`${x.s}، من الدقيقة ${x.at}. ${x.note}`, `${x.s}, from ${x.at}. ${x.note}`);
      go.dataset.t0 = x.t0; go.dataset.t1 = x.t1; go.hidden = !x.t0;
      $$('[data-step]', P).forEach(s => s.disabled = !bars[P.i + +s.dataset.step]);
      if (focus) b.focus();
    };
    bars.forEach((b, i) => b.onclick = () => pick(i));
    $('.fly.live').addEventListener('keydown', e => { const s = { ArrowLeft: 1, ArrowRight: -1 }[e.key]; if (s) { e.preventDefault(); pick(P.i + s * ltr, true); } });
    $$('[data-step]', P).forEach(s => s.onclick = () => pick(P.i + +s.dataset.step));
    P.hidden = false;
    pick(0);
  }

  // الملعب
  const court = $('.court');
  if (court) {
    const maps = $$('.seg button', court), zones = $$('.zone', court);
    court.dataset.of = 'me';
    maps.forEach(b => b.onclick = () => { court.dataset.of = b.dataset.map; press(maps, b); });
    zones.forEach(z => z.onclick = () => { const on = z.getAttribute('aria-pressed') !== 'true'; press(zones, on ? z : null); $$('.hm', court).forEach(m => on ? m.dataset.z = z.dataset.z : delete m.dataset.z); });
    const tip = $('#tip');
    $$('.hm').forEach(s => {
      const show = e => {
        const t = e.target.dataset && e.target.dataset.tip;
        tip.hidden = !t;
        if (t) { tip.textContent = t; tip.style.left = Math.min(e.clientX + 10, innerWidth - 190) + 'px'; tip.style.top = e.clientY - 44 + 'px'; }
      };
      s.addEventListener('pointermove', show); s.addEventListener('pointerdown', show); s.addEventListener('pointerleave', () => tip.hidden = true);
    });
  }

  // الأرقام
  const F = $$('.filters button'), rows = $$('.row');
  const filter = b => { press(F, b); const f = b.dataset.f; rows.forEach(r => r.hidden = f === 'gap' ? r.dataset.st !== 'gap' : f === 'top' && r.dataset.st === 'info'); $('#none').hidden = rows.some(r => !r.hidden); };
  F.forEach(b => b.onclick = () => filter(b));
  if (F.length) filter(rows.some(r => r.dataset.st !== 'info') ? F[0] : F[2]);

  // الخطة: علامات التمارين محفوظة في متصفحك
  const key = 'padel:' + (document.body.dataset.mid || ''), W = $$('.weeks button'), ticks = $$('.tick');
  let mem = {};
  try { mem = JSON.parse(localStorage.getItem(key)) || {}; } catch { /* التخزين مقفل: تشتغل لين تقفل الصفحة */ }
  const week = b => { press(W, b); $$('.week').forEach(w => w.hidden = w.dataset.week !== b.dataset.w); count(); };
  const count = () => { const t = ticks.filter(x => !x.closest('.week').hidden), n = t.filter(x => x.checked).length; $('#done').textContent = T(`خلصت ${n} من ${t.length} تمرين هذا الأسبوع`, `${n} of ${t.length} drills done this week`); $('.prog i').style.width = 100 * n / (t.length || 1) + '%'; };
  ticks.forEach(x => { x.checked = !!mem[x.dataset.k]; x.onchange = () => { x.checked ? mem[x.dataset.k] = 1 : delete mem[x.dataset.k]; try { localStorage.setItem(key, JSON.stringify(mem)); } catch { /* نفس الشي */ } count(); }; });
  W.forEach(b => b.onclick = () => week(b));
  if (W.length) week(W.find(b => ticks.some(x => x.closest('.week').dataset.week === b.dataset.w && !x.checked)) || W[0]);

  // كل جزء يطلع لما توصله
  if (!calm && 'IntersectionObserver' in window) {
    const eye = new IntersectionObserver(list => { let i = 0; for (const e of list) if (e.isIntersecting) { eye.unobserve(e.target); e.target.style.setProperty('--d', Math.min(i++, 6) * .07 + 's'); e.target.classList.add('seen'); e.target.classList.remove('wait'); } }, { rootMargin: '0px 0px -8% 0px' });
    $$('.lead>*,.sk,.fold,.now,.work h2,.score h2,.won9,.txt>*,.one>.cover,.weekly>*,.fly,.points>:not(.fly),.court>*,#clips h2,.clips article,.end .two>div>*,.last .w>*').forEach(x => { x.classList.add('wait'); eye.observe(x); });
  }

  // رابط لقسم مقفل يفتحه
  const reveal = () => { const s = location.hash.length > 1 && document.getElementById(location.hash.slice(1)); if (s && s.matches('details')) { s.open = true; s.scrollIntoView(); } };
  addEventListener('hashchange', reveal);
  document.addEventListener('click', e => { if (e.target.closest('a[href^="#"]')) setTimeout(reveal); });
  reveal();

  // ملف الساعة
  const watch = $('#watch');
  if (watch) watch.onchange = async () => {
    const m = $('#wmsg'), b = new FormData();
    if (!watch.files[0]) return;
    b.append('file', watch.files[0]);
    watch.disabled = true; m.textContent = T('نزامن الساعة مع الفيديو...', 'Syncing the watch with the video...');
    const r = await fetch(watch.dataset.url, { method: 'POST', body: b }).catch(() => null), j = r && await r.json().catch(() => ({}));
    watch.disabled = false;
    if (r?.ok) { m.textContent = T(`طابقنا ${j.strokes} ضربة. نعيد التحليل...`, `Matched ${j.strokes} shots. Analysing again...`); setTimeout(() => location.reload(), 1500); }
    else m.textContent = j?.error || T('ما وصل الملف. جرب مرة ثانية.', 'The file did not arrive. Try again.');
  };
});
