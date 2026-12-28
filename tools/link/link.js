// الرابط الخاص: يعرض التقرير، ويستقبل المقاطع. التحليل نفسه يصير برا الصفحة
{
  const $ = q => document.querySelector(q), $$ = q => [...document.querySelectorAll(q)];
  const MB = 1024 * 1024, MAX = 31 * MB, ROOM = 29 * MB, LOW = 1.8e6;
  const BUNNY = 'https://cdn.jsdelivr.net/npm/mediabunny@1.66.6/dist/bundles/mediabunny.min.mjs';
  const DRIVE = /^https:\/\/(drive|docs)\.google\.com\/(file\/d\/|open\?id=|uc\?(.*&)?id=)[\w-]{20,}/;
  const STATE = { sent: 'وصل. ننتظر نبدأ فيه', working: 'نحلله الحين', done: 'تقريرك جاهز', problem: 'ما ضبط' };
  const VOICE = { sent: 'وصل', working: 'نجهز صوتك الحين', done: 'الكوتش يتكلم بصوتك', problem: 'ما ضبط' };
  const bar = $('.bar'), rep = $('#rep'), send = $('#send'), voice = $('#voice'), go = $('#go'), pick = $('#pick'), msg = $('#msg'), ok = $('#ok');
  let reports = [], db = null, store = null, files = [], from = 'phone', busy = false, ready = false;
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };

  // التقارير
  const current = () => reports.find(r => location.hash === '#r-' + r.id) || reports[0];
  const show = () => {
    const page = { '#send': send, '#voice': voice }[location.hash], on = !!page, r = current();
    for (const x of [send, voice]) x.hidden = x !== page;
    rep.hidden = on || !r;
    go.textContent = on ? 'ارجع للتقرير' : 'أرسل مقطعك';
    go.href = on ? '#r-' + (r ? r.id : '') : '#send';
    go.hidden = on && !r; bar.className = 'bar dark top' + (on ? ' form' : '');
    pick.hidden = on || reports.length < 2;
    if (on) { rep.contentWindow?.postMessage('pause', '*'); scrollTo(0, 0); }
    else if (r) { pick.value = r.id; const u = `r/${r.id}/index.html`; if (rep.getAttribute('src') !== u) rep.src = u; }
  };
  addEventListener('hashchange', show);
  pick.onchange = () => location.hash = '#r-' + pick.value;
  addEventListener('message', e => {        // من التقرير: الشريط يختفي مع النزول، وزر الإرسال، وروابط المصادر تنفتح برا
    if (e.source !== rep.contentWindow) return;
    if (['top', 'on', 'off'].includes(e.data?.bar) && !rep.hidden) bar.className = `bar dark top ${e.data.bar}`;
    if (e.data?.go === 'send') location.hash = '#send';
    if (e.data?.chat) chat(e.data.chat);
    if (typeof e.data?.open !== 'string' || !e.data.open.startsWith('https://')) return;
    const a = el('a'); a.href = e.data.open; a.target = '_blank'; a.rel = 'noopener'; document.body.append(a); a.click(); a.remove();
  });
  // محادثة الكوتش: السؤال يجي من التقرير، والجواب من Claude على حساب اللي فاتح الرابط
  const NO = { not_granted: 'ما أخذنا إذنك نستخدم Claude. افتح الصفحة من جديد ووافق.', rate_limited: 'سألت كثير بوقت قصير. انتظر شوي وجرب.', session_expired: 'سجل دخولك في Claude من جديد، وافتح الرابط.', refused: 'ما أقدر أجاوب على هذا. اسألني عن مباراتك.' };
  const ask = Promise.resolve(self.claude?.use?.('sample')).catch(() => null);
  let asking = null;
  const chat = async c => {
    const tell = m => rep.contentWindow?.postMessage({ chat: m }, '*'), sample = await ask;
    if (!sample) return;
    if (c.hello) return tell({ ready: true });
    if (c.stop) { if (asking?.id === c.stop) asking.ac.abort(); return; }
    asking?.ac.abort();
    const me = asking = { id: c.id, ac: new AbortController() }, on = () => asking === me && !me.ac.signal.aborted;
    try {
      const r = await sample(c.turns, { cache: false, signal: me.ac.signal, onText: ({ text }) => { if (on()) tell({ id: c.id, text }); } });
      if (on()) tell({ id: c.id, text: r.text, done: true });
    } catch (e) {
      if (on()) tell({ id: c.id, error: NO[e?.code] || 'ما قدرت أجاوب الحين. جرب بعد شوي.', off: /^(not_|sampling_|capability_)/.test(e?.code || '') });
    }
  };
  fetch('reports.json').then(r => r.json()).then(x => { reports = x; pick.replaceChildren(...x.map(r => { const o = el('option', r.title); o.value = r.id; return o; })); }).catch(() => {}).finally(show);

  // الأسئلة تنحفظ في متصفحك، فما تعيدها كل مرة
  const val = n => $(`input[name=${n}]:checked`)?.value || '';
  const draft = () => ({ side: val('side'), hand: val('hand'), look: $('#look').value, url: $('#url').value, injury: $$('input[name=injury]:checked').map(i => i.value) });
  const keep = () => { try { localStorage.setItem('grow-send', JSON.stringify(draft())); } catch { /* التخزين مقفل */ } };
  try {
    const d = JSON.parse(localStorage.getItem('grow-send')) || {};
    for (const n of ['side', 'hand']) $$(`input[name=${n}]`).forEach(i => i.checked = i.value === d[n]);
    $('#look').value = d.look || ''; $('#url').value = d.url || '';
    $$('input[name=injury]').forEach(i => i.checked = (d.injury || []).includes(i.value));
    if (d.injury?.length) $('#inj').open = true;
  } catch { /* أول مرة */ }
  $('#f').addEventListener('input', keep);

  const source = k => { from = k; $$('[data-of]').forEach(x => x.hidden = x.dataset.of !== k); };
  $$('[data-from]').forEach(b => b.onclick = () => { source(b.dataset.from); $(from === 'drive' ? '#url' : '#file').focus(); });
  if ($('#url').value) source('drive');
  const size = n => n >= MB ? `${Math.round(n / MB)} ميقا` : `${Math.max(1, Math.round(n / 1024))} كيلو`;
  const draw = () => { $('#pf span').textContent = files.length ? 'زيد مقطع ثاني' : 'اختر المقطع من جوالك'; $('#files').replaceChildren(...files.map((f, i) => {
    const li = el('li'), x = el('button', 'شيله', 'x');
    x.type = 'button'; x.onclick = () => { if (!busy) { files.splice(i, 1); draw(); } };
    li.append(el('span', `${f.name} · ${size(f.size)}`), x);
    return li;
  })); };
  $('#file').onchange = e => { files.push(...[...e.target.files].filter(f => !files.some(g => g.name === f.name && g.size === f.size && g.lastModified === f.lastModified))); e.target.value = ''; msg.textContent = ''; draw(); };

  // الموقع يقبل mp4 لين 32 ميقا. فيديو الآيفون (mov) نحوله على جوالك، والكبير نصغره
  class Say extends Error {}
  const TO_DRIVE = 'ارفعه على Google Drive، وأرسل رابطه من هنا.';
  const fit = async (f, tick, tip = TO_DRIVE) => {
    if (['video/mp4', 'video/webm'].includes(f.type) && f.size <= MAX) return f;
    let out;
    try {
      const M = await import(BUNNY), small = f.size <= ROOM;
      for (let i = 0, rate = 0; i < 3 && !(out && out.size <= MAX); i++) {       // لو طلع أكبر من المتوقع نعيده بجودة أقل
        const input = new M.Input({ source: new M.BlobSource(f), formats: M.ALL_FORMATS }), track = await input.getPrimaryVideoTrack();
        rate = out ? rate * 0.9 * ROOM / out.size : Math.min(8e6, ROOM * 8 / await input.computeDuration() - 2e5);
        if (!small && rate < LOW) throw new Say(`"${f.name}" طويل على الإرسال من هنا. ${tip}`);
        const output = new M.Output({ format: new M.Mp4OutputFormat({ fastStart: 'in-memory' }), target: new M.BufferTarget() });
        const w = track?.displayWidth, h = track?.displayHeight, tall = rate < 3.2e6 ? 720 : 1080;
        const video = small && !out ? {} : { codec: 'avc', bitrate: Math.round(rate), frameRate: 30, keyFrameInterval: 2, forceTranscode: true, ...(Math.min(w, h) > tall ? (w > h ? { height: tall } : { width: tall }) : {}) };
        const c = await M.Conversion.init({ input, output, tracks: 'primary', video, audio: {} });
        if (!c.isValid || !c.utilizedTracks.some(t => t.type === 'video')) throw new Error('codec');
        c.onProgress = tick;
        await c.execute();
        out = new Blob([output.target.buffer], { type: 'video/mp4' });
      }
    } catch (e) {
      if (e instanceof Say) throw e;
      console.warn(e);
      throw new Say(`ما قدرنا نجهز "${f.name}" على هذا الجهاز. ${tip}`);
    }
    if (out.size > MAX) throw new Say(`"${f.name}" كبير على الإرسال من هنا. ${tip}`);
    return out;
  };
  const why = (e, tip = TO_DRIVE) => e instanceof Say ? e.message : ({
    too_large: `المقطع أكبر من المسموح. ${tip}`, unsupported_type: e?.message, quota_or_state: 'مساحة الرابط امتلت. احذف مقطع قديم وجرب.', quota_exceeded: 'مساحة الرابط امتلت. احذف مقطع قديم وجرب.',
    rate_limited: 'أرسلت كثير بوقت قصير. انتظر دقيقة وجرب.', upstream_auth: 'سجل دخولك في Claude من جديد، وافتح الرابط.' })[e?.code] || 'ما وصل. تأكد من النت وجرب مرة ثانية.';

  $('#f').onsubmit = async e => {
    e.preventDefault();
    if (busy) return;
    const d = draft(), url = d.url.trim(), stop = t => { msg.textContent = t; };
    if (!ready) return stop('لحظة، نتصل بالرابط.');
    if (from === 'phone' && !files.length) return stop('اختر المقطع أول.');
    if (from === 'drive' && !DRIVE.test(url)) return stop('الصق رابط ملف من Google Drive.');
    if (!d.side || !d.hand) return stop('حدد وين تلعب وبأي يد.');
    if (d.look.trim().length < 3) return stop('اكتب وش لابس ووين واقف، عشان نعرف أي واحد أنت.');
    if (!db || (from === 'phone' && !store)) return stop('الإرسال لصاحب الرابط بس. سجل دخولك في Claude وافتح الرابط مرة ثانية.');
    busy = ok.disabled = true;
    const base = { side: d.side, hand: d.hand, look: d.look.trim(), injury: d.injury, status: 'sent', note: '', report: '' };
    let n = 0;
    try {
      if (from === 'drive') { msg.textContent = 'نرسل الرابط…'; await db.collection('clips').add({ ...base, name: 'رابط Drive', drive: url, at: new Date().toISOString() }); $('#url').value = ''; n++; }
      else while (files.length) {
        const f = files[0], all = files.length > 1 ? ` (باقي ${files.length})` : '';
        msg.textContent = `نجهز المقطع…${all}`;
        const b = await fit(f, p => msg.textContent = `نجهز المقطع ${Math.round(100 * p)}%…${all} خل الصفحة مفتوحة`);
        msg.textContent = `نرفع المقطع (${size(b.size)})…${all} خل الصفحة مفتوحة`;
        const a = await store.upload(b);
        try { await db.collection('clips').add({ ...base, name: f.name.slice(0, 120), asset: a.id, size: a.sizeBytes, at: new Date().toISOString() }); }
        catch (x) { store.delete(a.id).catch(() => {}); throw x; }
        files.shift(); draw(); n++;
      }
      msg.textContent = n > 1 ? `وصلت ${n} مقاطع. ارجع لمحادثتنا واكتب: أرسلت` : 'وصل. ارجع لمحادثتنا واكتب: أرسلت';
    } catch (x) { msg.textContent = (n ? `وصل ${n}، والباقي لا. ` : '') + why(x); }
    keep(); busy = ok.disabled = false;
  };

  // صوت الكوتش: تسجيل واحد، والجديد يجي فوق القديم
  const AGAIN = 'سجل من جديد، 30 ثانية تكفي.', NEED = 12;
  const vok = $('#vok'), vmsg = $('#vmsg'), vplay = $('#vplay');
  let mine = null;
  const long = f => new Promise(r => { const v = el('video'), u = URL.createObjectURL(f), end = d => { clearTimeout(t); URL.revokeObjectURL(u); r(d); }, t = setTimeout(end, 5000, NaN); v.preload = 'metadata'; v.onloadedmetadata = () => end(v.duration); v.onerror = () => end(NaN); v.src = u; });
  const take = f => {        // نعرض التسجيل عليه قبل الإرسال، عشان ما ينرسل مقطع ثاني بالغلط
    if (vplay.src) { URL.revokeObjectURL(vplay.src); vplay.removeAttribute('src'); vplay.load(); }
    mine = f; $('#vsee').hidden = vok.hidden = !f; $('#vcl').classList.toggle('again', !!f);
    $('#vcl span').textContent = f ? 'سجل من جديد' : 'افتح كاميرا السيلفي وتكلم';
    if (f) vplay.src = URL.createObjectURL(f);
  };
  for (const i of [$('#vcam'), $('#vfile')]) i.onchange = () => { const f = i.files[0]; if (f && !busy) { vmsg.textContent = ''; take(f); } i.value = ''; };
  $('#vf').onsubmit = async e => {
    e.preventDefault();
    const f = mine, stop = t => { vmsg.textContent = t; };
    if (busy || !f) return;
    busy = vok.disabled = true; vplay.pause();
    stop('لحظة، نتصل بالرابط.');
    await linked;
    try {
      if (!db || !store) throw new Say('الإرسال لصاحب الرابط بس. سجل دخولك في Claude وافتح الرابط مرة ثانية.');
      if (await long(f) < NEED) throw new Say('التسجيل قصير. نحتاج 20 ثانية على الأقل.');
      stop('نجهز التسجيل…');
      const b = await fit(f, p => stop(`نجهز التسجيل ${Math.round(100 * p)}%… خل الصفحة مفتوحة`), AGAIN);
      stop(`نرفع التسجيل (${size(b.size)})… خل الصفحة مفتوحة`);
      const a = await store.upload(b);
      try { await db.collection('voice').add({ name: 'تسجيل صوتك', asset: a.id, size: a.sizeBytes, status: 'sent', note: '', at: new Date().toISOString() }); }
      catch (x) { store.delete(a.id).catch(() => {}); throw x; }
      take(null);
      stop('وصل. ارجع لمحادثتنا واكتب: أرسلت');
    } catch (x) { stop(why(x, AGAIN)); }
    busy = vok.disabled = false;
  };

  // اللي أرسلته وحالته
  const paint = (docs, o) => {
    o.box.hidden = !docs.length;
    o.list.replaceChildren(...docs.map(s => ({ id: s.id, ...s.data() })).sort((a, b) => String(b.at).localeCompare(String(a.at))).map(c => {
      const li = el('li'), t = el('span'), when = new Date(c.at), x = el('button', o.del, 'x');
      t.append(el('b', c.name), el('small', [o.state[c.status] || o.state.sent, c.note, isNaN(when) ? '' : when.toLocaleDateString('ar', { calendar: 'gregory', numberingSystem: 'latn', day: 'numeric', month: 'long' })].filter(Boolean).join(' · ')));
      li.append(t);
      if (c.status === 'done' && reports.some(r => r.id === c.report)) { const a = el('a', 'شوفه', 'btn hot'); a.href = '#r-' + c.report; li.append(a); }
      x.onclick = async () => {
        if (x.dataset.sure !== '1') { x.dataset.sure = '1'; x.textContent = 'متأكد؟'; setTimeout(() => { x.dataset.sure = ''; x.textContent = o.del; }, 4000); return; }
        x.disabled = true;
        try { if (c.asset && store) await store.delete(c.asset); await db.doc(`${o.name}/${c.id}`).delete(); if (o.gone) o.msg.textContent = o.gone; } catch (e) { x.disabled = false; o.msg.textContent = why(e); }
      };
      li.append(x);
      return li;
    }));
  };
  const SENT = [
    { name: 'clips', box: $('#mine'), list: $('#list'), msg, state: STATE, del: 'احذف' },
    { name: 'voice', box: $('#vmine'), list: $('#vlist'), msg: vmsg, state: VOICE, del: 'احذف صوتي', gone: 'انحذف من الرابط. اكتب لنا في المحادثة: احذف صوتي، ونحذف النسخة الثانية.' },
  ];
  const linked = (async () => {
    const use = n => Promise.resolve(self.claude?.use?.(n)).catch(() => null);
    [db, store] = await Promise.all([use('db'), use('assets')]);
    db = db || null; store = store || null; ready = true;
    if (msg.textContent.startsWith('لحظة')) msg.textContent = db ? '' : 'الإرسال لصاحب الرابط بس. سجل دخولك في Claude وافتح الرابط مرة ثانية.';
    if (db) for (const o of SENT) db.collection(o.name).onSnapshot(s => paint(s.docs, o), () => {});
  })();
}
