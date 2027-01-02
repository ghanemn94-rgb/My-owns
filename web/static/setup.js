const T = (ar, en) => document.documentElement.lang === 'en' ? en : ar;
const D = JSON.parse(document.getElementById('data').textContent), [W, H] = D.size, NS = 'http://www.w3.org/2000/svg';
const pick = document.getElementById('pick'), court = document.getElementById('court'), time = document.getElementById('time'), clock = document.getElementById('clock');
const go = document.getElementById('go'), err = document.getElementById('err'), no = document.getElementById('nocourt'), hname = document.getElementById('hname');
const ok = document.getElementById('courtok'), s2 = document.getElementById('s2'), lens = document.getElementById('lens'), pad = D.pad * W, START = go.textContent, enough = document.getElementById('enough');
let tap = null, sel = null, sure = false;
const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); p && p.append(e); return e; };
pick.querySelector('svg').setAttribute('viewBox', `0 0 ${W} ${H}`);
court.querySelector('svg').setAttribute('viewBox', `${-pad} 0 ${W + 2 * pad} ${H}`);
const at = (e, box) => { const r = box.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };

// اللقطة والضغط على نفسك
time.max = Math.max(0, D.duration - 0.5); time.value = D.t;
const showTime = () => { const t = Math.round(time.value); clock.textContent = `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`; };
const load = () => { const u = `/m/${D.id}/frame?t=${time.value}`; if (!D.only) pick.querySelector('img').src = u; court.querySelector('img').src = u; };
time.oninput = showTime;
time.onchange = () => { tap = null; pick.querySelector('svg').replaceChildren(); ready(); load(); };
pick.addEventListener('click', e => {
  const [x, y] = at(e, pick);
  tap = { t: +time.value, x, y };
  const s = pick.querySelector('svg');
  s.replaceChildren();
  el('circle', { cx: x * W, cy: y * H, r: W * 0.028, fill: 'none', stroke: '#000', 'stroke-width': W / 160 }, s);
  el('circle', { cx: x * W, cy: y * H, r: W * 0.028, fill: 'none', stroke: '#DDF23F', 'stroke-width': W / 300 }, s);
  ready();
});
const ready = () => { go.disabled = !((tap || D.only) && (no.checked || ok.checked || s2.hidden)); if (enough) enough.disabled = go.disabled; };
ok.onchange = ready;

// الملعب: نحل المصفوفة من النقاط الأربع ونرسم الخطوط
function solve(src, dst) {
  const A = [];
  src.forEach(([x, y], i) => { const [u, v] = dst[i]; A.push([x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]); });
  for (let c = 0; c < 8; c++) {
    let p = c;
    for (let r = c + 1; r < 8; r++) if (Math.abs(A[r][c]) > Math.abs(A[p][c])) p = r;
    [A[c], A[p]] = [A[p], A[c]];
    if (Math.abs(A[c][c]) < 1e-9) return null;
    for (let r = 0; r < 8; r++) if (r !== c) { const k = A[r][c] / A[c][c]; for (let j = c; j < 9; j++) A[r][j] -= k * A[c][j]; }
  }
  return A.map((r, i) => r[8] / r[i]).concat(1);
}
const names = Object.keys(D.points), P = structuredClone(D.points), svg = court.querySelector('svg');
const lines = el('g', { fill: 'none', 'stroke-width': W / 300, stroke: '#DDF23F' }, svg), dots = el('g', {}, svg);
const far = el('text', { fill: '#DDF23F', stroke: '#000', 'stroke-width': W / 200, 'paint-order': 'stroke', 'font-size': W / 27, 'text-anchor': 'middle' }, svg); far.textContent = T('خط الإرسال البعيد', 'Far service line');
// أي تعديل يلغي التأكيد، لأنه كان على الخطوط القديمة
const moved = () => { ok.checked = false; sure = false; go.textContent = START; err.textContent = ''; ready(); };
function zoom(k) {      // الإصبع يغطي النقطة، فنكبرها في الزاوية الثانية
  lens.hidden = !k; if (!k) return;
  const im = court.querySelector('img'), s = im.naturalWidth / W, r = W / 22, [x, y] = P[k], c = lens.getContext('2d'), z = 140 / r;
  lens.className = x < W / 2 ? 'r' : '';
  c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = '#000'; c.fillRect(0, 0, 280, 280);
  if (s) c.drawImage(im, (x - r) * s, (y - r) * s, 2 * r * s, 2 * r * s, 0, 0, 280, 280);
  c.setTransform(z, 0, 0, z, 140 - x * z, 140 - y * z); c.strokeStyle = '#DDF23F'; c.lineWidth = 3 / z;
  for (const p of lines.children) c.stroke(new Path2D(p.getAttribute('d')));
}
// عدسة واسعة تقوّس الخطوط: نفس معادلة padel/court.py. flat يعدل النقطة، وbent يرجعها لمكانها في الصورة
const B = D.bend || 0, S = W / 2;
const flat = ([x, y]) => { const a = (x - S) / S, b = (y - H / 2) / S, k = 1 + B * (a * a + b * b); return [a * k * S + S, b * k * S + H / 2]; };
const bent = (x, y) => {
  if (!B) return [x, y];
  const a = (x - S) / S, b = (y - H / 2) / S, R = Math.hypot(a, b) || 1e-9; let r = R / Math.cbrt(1 + Math.abs(B) * R * R);
  for (let i = 0; i < 25; i++) r -= (r + B * r ** 3 - R) / Math.max(1 + 3 * B * r * r, 0.05);
  return [a * r / R * S + S, b * r / R * S + H / 2];
};
function draw() {
  lines.replaceChildren();
  const h = solve(names.map(k => D.model[k]), names.map(k => flat(P[k])));
  if (h) { const w = h[6] * 5 + h[7] * 3.05 + 1; const q = bent((h[0] * 5 + h[1] * 3.05 + h[2]) / w, (h[3] * 5 + h[4] * 3.05 + h[5]) / w); far.setAttribute('x', q[0]); far.setAttribute('y', q[1] - W / 60); }
  if (h) for (const [a, b] of [...D.lines, ...D.edges]) {
    let d = '', pen = false;
    for (let i = 0; i <= 20; i++) {
      const x = a[0] + (b[0] - a[0]) * i / 20, y = a[1] + (b[1] - a[1]) * i / 20, w = h[6] * x + h[7] * y + 1;
      if (w <= 1e-6) { pen = false; continue; }
      const q = bent((h[0] * x + h[1] * y + h[2]) / w, (h[3] * x + h[4] * y + h[5]) / w);
      d += `${pen ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`; pen = true;
    }
    el('path', a[1] === 10 && b[1] === 10 ? { d, 'stroke-dasharray': `${W / 80} ${W / 120}` } : { d }, lines);      // الشبكة متقطعة
  }
  names.forEach((k, i) => { const g = dots.children[i]; g.setAttribute('transform', `translate(${P[k]})`); });
}
names.forEach(k => {
  const g = el('g', { tabindex: 0, role: 'button', 'aria-label': D.labels[k], style: 'cursor:grab' }, dots), r = W / 60;
  el('circle', { r: r * 2.4, fill: 'transparent' }, g);
  el('circle', { r, fill: 'rgba(0,0,0,.25)', stroke: '#000', 'stroke-width': W / 200 }, g);
  el('circle', { r, fill: 'none', stroke: '#fff', 'stroke-width': W / 380 }, g);
  el('circle', { r: W / 500, fill: '#fff' }, g);
  g.addEventListener('pointerdown', e => { sel = k; g.setPointerCapture(e.pointerId); hname.textContent = D.labels[k]; zoom(k); e.preventDefault(); });
  g.addEventListener('pointermove', e => { if (sel !== k) return; const [x, y] = at(e, court); P[k] = [Math.min(1, Math.max(0, x)) * (W + 2 * pad) - pad, Math.min(1, Math.max(0, y)) * H]; draw(); zoom(k); moved(); });
  for (const n of ['pointerup', 'pointercancel']) g.addEventListener(n, () => { sel = null; zoom(); });
  g.addEventListener('focus', () => hname.textContent = D.labels[k]);
  g.addEventListener('keydown', e => { const m = { ArrowLeft: [-3, 0], ArrowRight: [3, 0], ArrowUp: [0, -3], ArrowDown: [0, 3] }[e.key]; if (m) { P[k] = [P[k][0] + m[0], P[k][1] + m[1]]; draw(); moved(); e.preventDefault(); } });
});
no.checked = D.no_court; if (D.auto) ok.checked = true;       // واثقين: ما عليه إلا يضغط على نفسه. وأي تعديل يرجّع سؤال التأكيد
no.onchange = () => { court.style.opacity = no.checked ? .35 : 1; document.getElementById('okrow').hidden = no.checked; ready(); };
if (D.again && (D.ok || D.no_court) && location.search.includes('t=')) s2.hidden = true;
no.onchange(); draw(); showTime(); load();

const send = async more => {
  go.disabled = true; if (enough) enough.disabled = true; err.textContent = '';
  const r = await fetch(D.only ? `/c/${D.id}/court` : `/m/${D.id}/setup`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ court_points: P, no_court: no.checked, court_ok: ok.checked, sure, more, tap: { ...tap, ask: D.ask } }) }).catch(() => null);
  const j = r && await r.json().catch(() => ({}));
  if (r?.ok) location.href = j.next;
  else { err.textContent = j?.error || T('ما وصل الطلب. جرب مرة ثانية.', 'The request did not go through. Try again.'); ready(); if (j?.doubt) { sure = true; go.textContent = T('كمّل بأرقام تقريبية', 'Continue with approximate numbers'); } }
};
go.onclick = () => send(!!enough);
if (enough) enough.onclick = () => send(false);
