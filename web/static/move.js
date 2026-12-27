// العلامات فوق مقطع "المفروض": دائرة على المكان المقصود ومعها عبارة، وفي لقطات الملعب خط تحت كل لاعب. الإطار 1000 × 562.
// moveSVG(أماكن اللقطة، {joint، label، hold، court})
(function (g) {
  const n = v => Math.round(v * 10) / 10, HOT = '#DDF23F', INK = '#2A0F33';
  let ctx; const wide = t => typeof document === 'undefined' ? 60 + t.length * 22 : ((ctx = ctx || document.createElement('canvas').getContext('2d')).font = '600 40px Alex', ctx.measureText(t).width + 64);
  const text = (x, y, t, w) => `<g transform="translate(${n(x)} ${n(y)})"><rect x="${n(-w / 2)}" y="-37" width="${n(w)}" height="66" rx="33" fill="${HOT}"/><text text-anchor="middle" y="10" font-size="40" font-weight="600" fill="${INK}">${t}</text></g>`;
  const ring = (q, r, a) => ['#190321', HOT].map((c, i) => `<circle cx="${n(q[0])}" cy="${n(q[1])}" r="${n(r)}" fill="none" stroke="${c}" stroke-width="${i ? 8 : 15}" opacity="${n(a)}"/>`).join('');
  const under = (q, c) => ['#190321', c].map((k, i) => `<ellipse cx="${n(q[0])}" cy="${n(q[1])}" rx="44" ry="14" fill="none" stroke="${k}" stroke-width="${i ? 6 : 11}"/>`).join('');

  g.moveSVG = (p, o = {}) => {
    const h = o.hold || 0, r = o.joint && o.joint[0] === 'racket' ? 62 : 44, w = o.label ? wide(o.label) : 0, lim = (v, a, b) => Math.max(a, Math.min(b, v));
    if (o.court) {
      const a = p.me, b = p.mate, x = (a[0] + b[0]) / 2, y = Math.max(a[1], b[1]) + 74;
      return under(b, '#fff') + under(a, HOT) + (h > 0 ? `<g opacity="${n(h)}">${o.label ? text(lim(x, w / 2 + 24, 976 - w / 2), lim(y, 60, 505), o.label, w) : ''}</g>` : '');
    }
    const Q = (o.joint || []).map(j => p[j]).filter(Boolean);
    if (!(h > 0)) return '';
    const m = Q.length ? Q.reduce((s, q) => [s[0] + q[0] / Q.length, s[1] + q[1] / Q.length], [0, 0]) : [500, 90], right = m[0] < 500, edge = Q.length ? (right ? Math.max : Math.min)(...Q.map(q => q[0])) : 500;
    const x = Q.length ? edge + (right ? 1 : -1) * (r + 30 + w / 2) : 500;                 // العبارة جنب الدائرة، على الجهة الأوسع
    return Q.map(q => ring(q, r * (1.5 - .5 * h), h)).join('') + (o.label ? `<g opacity="${n(h)}">${text(lim(x, w / 2 + 24, 976 - w / 2), lim(m[1], 60, 505), o.label, w)}</g>` : '');
  };
})(typeof window === 'undefined' ? globalThis : window);
