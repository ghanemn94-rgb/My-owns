const D = JSON.parse(document.getElementById('data').textContent), [W, H] = D.size, NS = 'http://www.w3.org/2000/svg';
const pick = document.getElementById('pick'), court = document.getElementById('court'), time = document.getElementById('time'), clock = document.getElementById('clock');
const go = document.getElementById('go'), err = document.getElementById('err'), no = document.getElementById('nocourt'), hname = document.getElementById('hname');
let tap = null, sel = null;
const el = (n, a, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); p && p.append(e); return e; };
for (const s of [pick, court]) s.querySelector('svg').setAttribute('viewBox', `0 0 ${W} ${H}`);
const at = (e, box) => { const r = box.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };

// اللقطة والضغط على نفسك
time.max = Math.max(0, D.duration - 0.5); time.value = D.t;
const showTime = () => { const t = Math.round(time.value); clock.textContent = `${Math.floor(t / 60)}:${String(t % 60).padStart(2, '0')}`; };
const load = () => { const u = `/m/${D.id}/frame?t=${time.value}`; pick.querySelector('img').src = u; court.querySelector('img').src = u; };
time.oninput = showTime;
time.onchange = () => { tap = null; pick.querySelector('svg').replaceChildren(); ready(); load(); };
pick.addEventListener('click', e => {
  const [x, y] = at(e, pick);
  tap = { t: +time.value, x, y };
  const s = pick.querySelector('svg');
  s.replaceChildren();
  el('circle', { cx: x * W, cy: y * H, r: W * 0.028, fill: 'none', stroke: '#000', 'stroke-width': W / 160 }, s);
  el('circle', { cx: x * W, cy: y * H, r: W * 0.028, fill: 'none', stroke: '#ff5a2e', 'stroke-width': W / 300 }, s);
  ready();
});
const ready = () => go.disabled = !tap;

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
const lines = el('g', { fill: 'none', 'stroke-width': W / 300, stroke: '#ff5a2e' }, svg), dots = el('g', {}, svg);
function draw() {
  lines.replaceChildren();
  const h = solve(names.map(k => D.model[k]), names.map(k => P[k]));
  if (h) for (const [a, b] of [...D.lines, ...D.edges]) {
    let d = '', pen = false;
    for (let i = 0; i <= 20; i++) {
      const x = a[0] + (b[0] - a[0]) * i / 20, y = a[1] + (b[1] - a[1]) * i / 20, w = h[6] * x + h[7] * y + 1;
      if (w <= 1e-6) { pen = false; continue; }
      d += `${pen ? 'L' : 'M'}${((h[0] * x + h[1] * y + h[2]) / w).toFixed(1)} ${((h[3] * x + h[4] * y + h[5]) / w).toFixed(1)}`; pen = true;
    }
    el('path', { d }, lines);
  }
  names.forEach((k, i) => { const g = dots.children[i]; g.setAttribute('transform', `translate(${P[k]})`); });
}
names.forEach(k => {
  const g = el('g', { tabindex: 0, role: 'button', 'aria-label': D.labels[k], style: 'cursor:grab' }, dots), r = W / 60;
  el('circle', { r: r * 2.4, fill: 'transparent' }, g);
  el('circle', { r, fill: 'rgba(0,0,0,.25)', stroke: '#000', 'stroke-width': W / 200 }, g);
  el('circle', { r, fill: 'none', stroke: '#fff', 'stroke-width': W / 380 }, g);
  el('circle', { r: W / 500, fill: '#fff' }, g);
  g.addEventListener('pointerdown', e => { sel = k; g.setPointerCapture(e.pointerId); hname.textContent = D.labels[k]; e.preventDefault(); });
  g.addEventListener('pointermove', e => { if (sel !== k) return; const [x, y] = at(e, court); P[k] = [Math.min(1, Math.max(0, x)) * W, Math.min(1, Math.max(0, y)) * H]; draw(); });
  g.addEventListener('pointerup', () => sel = null);
  g.addEventListener('focus', () => hname.textContent = D.labels[k]);
  g.addEventListener('keydown', e => { const m = { ArrowLeft: [-3, 0], ArrowRight: [3, 0], ArrowUp: [0, -3], ArrowDown: [0, 3] }[e.key]; if (m) { P[k] = [P[k][0] + m[0], P[k][1] + m[1]]; draw(); e.preventDefault(); } });
});
no.checked = D.no_court;
no.onchange = () => court.style.opacity = no.checked ? .35 : 1;
no.onchange(); draw(); showTime(); load();
if (D.again && location.search.includes('t=')) document.getElementById('s2').hidden = true;

go.onclick = async () => {
  go.disabled = true; err.textContent = '';
  const r = await fetch(`/m/${D.id}/setup`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ court_points: P, no_court: no.checked, tap }) }).catch(() => null);
  const j = r && await r.json().catch(() => ({}));
  if (r?.ok) location.href = j.next;
  else { err.textContent = j?.error || 'ما وصل الطلب. جرب مرة ثانية.'; go.disabled = false; }
};
