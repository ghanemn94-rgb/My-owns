// المقطع: قص الطويل، والضغط على نفسك، ولحظة الضربة (اختياري)
const D = JSON.parse(document.getElementById('data').textContent), $ = i => document.getElementById(i), [W, H] = D.size, NS = 'http://www.w3.org/2000/svg';
const v = document.querySelector('#pick video'), svg = document.querySelector('#pick svg'), time = $('time'), go = $('go'), err = $('err'), play = $('play');
let tap = D.tap, key = D.key, seeking = false, want = null;
svg.setAttribute('viewBox', `0 0 ${W} ${H}`); document.getElementById('pick').style.aspectRatio = `${W}/${H}`;
time.max = Math.max(0, D.duration - 0.05);
const show = t => `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`;
const seek = t => { want = Math.min(+time.max, Math.max(0, t)); time.value = want; $('clock').textContent = show(want); draw(); if (!seeking) { seeking = true; v.currentTime = want; } };
v.addEventListener('seeked', () => { seeking = false; if (want !== null && Math.abs(v.currentTime - want) > 0.004) { seeking = true; v.currentTime = want; } });
v.addEventListener('timeupdate', () => { if (!v.paused) { want = v.currentTime; time.value = want; $('clock').textContent = show(want); draw(); } });
for (const e of ['play', 'pause']) v.addEventListener(e, () => { play.textContent = v.paused ? D.say.play : D.say.stop; });
play.onclick = () => v.paused ? v.play() : v.pause();
time.oninput = () => { v.pause(); seek(+time.value); };
document.querySelectorAll('[data-by]').forEach(b => b.onclick = () => { v.pause(); seek((want ?? v.currentTime) + b.dataset.by / D.fps); });
// الدائرة تبان على اللقطة اللي ضغطت فيها بس، لأنك تتحرك بعدها
const ring = (x, y, w, c) => { const e = document.createElementNS(NS, 'circle'), r = Math.max(W, H) * 0.022; for (const [k, q] of Object.entries({ cx: x * W, cy: y * H, r, fill: 'none', stroke: c, 'stroke-width': w })) e.setAttribute(k, q); svg.append(e); };
function draw() { svg.replaceChildren(); if (tap && Math.abs(tap.t - (want ?? 0)) < 0.12) { const s = Math.max(W, H); ring(tap.x, tap.y, s / 130, '#190321'); ring(tap.x, tap.y, s / 260, '#DDF23F'); } }
const net = () => document.querySelector('input[name=net]:checked')?.value;
const ready = () => { if (!go) return; const left = tap ? net() ? '' : D.say.net : D.say.tap; go.disabled = !!left; $('left').textContent = left; };
const send = async (url, body, btn) => {
  btn.disabled = true; err.textContent = '';
  const r = await fetch(url, { method: 'POST', body, headers: typeof body === 'string' ? { 'Content-Type': 'application/json' } : {} }).catch(() => null), j = r && await r.json().catch(() => ({}));
  if (r?.ok) location.href = j.next; else { err.textContent = j?.error || D.say.fail; btn.disabled = false; }
};
if (go) {
  $('pick').addEventListener('click', e => { v.pause(); const r = e.currentTarget.getBoundingClientRect(); tap = { t: want ?? v.currentTime, x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height }; draw(); ready(); });
  document.querySelectorAll('input[name=net]').forEach(i => i.addEventListener('change', ready));
  const un = $('unmark'), mark = () => { un.hidden = key === null; un.querySelector('bdi').textContent = key === null ? '' : show(key); };
  $('mark').onclick = () => { v.pause(); key = want ?? v.currentTime; mark(); };
  un.onclick = () => { key = null; mark(); };
  mark(); ready();
  go.onclick = () => send(`/c/${D.id}/setup`, JSON.stringify({ tap, key, net: net() }), go);
} else {
  let a = 0, b = Math.min(D.duration, D.max);
  const A = $('cutA'), B = $('cutB'), cut = $('cut'), put = () => { A.querySelector('bdi').textContent = show(a); B.querySelector('bdi').textContent = show(b); cut.disabled = b - a < D.min || b - a > D.max + 0.01; };
  A.onclick = () => { a = want ?? v.currentTime; if (b <= a || b - a > D.max) b = Math.min(D.duration, a + D.max); put(); };
  B.onclick = () => { b = want ?? v.currentTime; if (b <= a || b - a > D.max) a = Math.max(0, b - D.max); put(); };
  put(); cut.onclick = () => { const f = new FormData(); f.set('a', a); f.set('b', b); send(`/c/${D.id}/trim`, f, cut); };
}
seek(tap ? tap.t : Math.min(1, D.duration / 3));
