// "المفروض": الكوتش من الخلف يسوي حركة محترف حقيقية (moves.json)، أو فريق محترف يتحرك في الملعب. الإطار 1000 × 562.
// swingSVG(حركة، رقم اللقطة، {key، joint، label، hold، left}) و courtSVG(مسار، رقم اللقطة، {label، hold})
(function (g) {
  const n = v => Math.round(v * 10) / 10, C = { ink: '#2A0F33', ink2: '#4B2059', ink3: '#6E3A86', skin: '#D98F66', skin2: '#A2543F', hot: '#DDF23F', hot2: '#A9BF1E', shade: '#D9CDEB', bg: '#BDA6E6', on: '#CDBBEE' };
  const J = { nose: 0, earL: 1, earR: 2, shL: 3, shR: 4, elL: 5, elR: 6, wrL: 7, wrR: 8, hipL: 9, hipR: 10, knL: 11, knR: 12, anL: 13, anR: 14 };
  const S = 345, OX = 500, OY = 322, mix = (a, b, u) => [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u], sub = (a, b) => [a[0] - b[0], a[1] - b[1]], len = a => Math.hypot(a[0], a[1]) || 1e-6, ang = a => Math.atan2(a[1], a[0]);
  const text = (x, y, t, w) => `<g transform="translate(${n(x)} ${n(y)})"><rect x="${n(-w / 2)}" y="-37" width="${n(w)}" height="66" rx="33" fill="${C.hot}"/><text text-anchor="middle" y="10" font-size="40" font-weight="600" fill="${C.ink}" style="font-family:var(--disp)" direction="rtl">${t}</text></g>`;
  let ctx; const wide = t => typeof document === 'undefined' ? 60 + t.length * 22 : ((ctx = ctx || document.createElement('canvas').getContext('2d')).font = '600 40px Alex', ctx.measureText(t).width + 64);

  function pose(m, f) {      // مكان كل مفصل في الإطار، بين لقطتين
    const i = Math.max(0, Math.min(m.kps.length - 1, f)), a = Math.floor(i), b = Math.min(a + 1, m.kps.length - 1), A = m.kps[a], B = m.kps[b], u = i - a;
    return Array.from({ length: 15 }, (_, j) => [OX + S * (A[2 * j] + (B[2 * j] - A[2 * j]) * u) / 1000, OY + S * (A[2 * j + 1] + (B[2 * j + 1] - A[2 * j + 1]) * u) / 1000]);
  }
  const ballAt = (m, f) => { const a = m.ball[Math.floor(f)], b = m.ball[Math.min(Math.floor(f) + 1, m.ball.length - 1)]; if (!a || !b || f < 0) return null; const q = mix(a, b, f % 1); return [OX + S * q[0] / 1000, OY + S * q[1] / 1000]; };

  function racketAngle(m, f, hit) {      // الداتا ما فيها مضرب: ياخذ اتجاه الساعد، ووقت الضربة يأشر على الكرة
    const arm = q => { const P = pose(m, q); return ang(sub(P[J.wrR], P[J.elR])); }, wrap = v => Math.atan2(Math.sin(v), Math.cos(v));
    const soft = x => { let s = 0, c = 0; for (let k = -3; k <= 3; k++) { const a = arm(x + k), w = 4 - Math.abs(k); s += w * Math.sin(a); c += w * Math.cos(a); } return Math.atan2(s, c); }, base = soft(f);
    const b = ballAt(m, hit), P = pose(m, hit), d = b ? wrap(ang(sub(b, P[J.wrR])) - soft(hit)) : 0, q = f - hit;
    const near = Math.exp(-q * q / 50), cock = q < 0 ? Math.min(1, -q / 9) * Math.exp(-Math.pow((q + 14) / 16, 2)) : 0;      // قبل الضربة المضرب مرفوع
    return base + d * (0.35 + 0.65 * near) + wrap(-Math.PI / 2 - base) * 0.55 * cock * (1 - near);
  }

  function limb(a, b, w1, w2, fill, shade) {      // طرف يضيق، ونصه ظل
    const v = sub(b, a), L = len(v), p = [-v[1] / L, v[0] / L], q = (o, s, w) => `${n(o[0] + p[0] * s * w)} ${n(o[1] + p[1] * s * w)}`;
    return `<path d="M${q(a, 1, w1)}L${q(b, 1, w2)}A${n(w2)} ${n(w2)} 0 0 0 ${q(b, -1, w2)}L${q(a, -1, w1)}A${n(w1)} ${n(w1)} 0 0 0 ${q(a, 1, w1)}Z" fill="${fill}"/>` + (shade ? `<path d="M${q(a, v[1] > 0 ? -.1 : .1, w1)}L${q(b, v[1] > 0 ? -.1 : .1, w2)}L${q(b, v[1] > 0 ? -1 : 1, w2)}L${q(a, v[1] > 0 ? -1 : 1, w1)}Z" fill="${shade}"/>` : '');
  }
  const leg = (h, k, a, dark) => { const toe = [a[0] + (a[0] > h[0] ? 12 : -12), a[1] + 9]; return limb(k, a, 17, 11, C.skin, C.skin2) + limb(mix(k, a, .62), a, 13, 12, '#fff', C.shade) + limb(h, mix(h, k, .78), 33, 27, dark ? C.ink2 : C.ink3, dark ? C.ink : C.ink2) + limb(mix(h, k, .74), k, 22, 18, C.skin, C.skin2) + limb([a[0], a[1] + 6], toe, 13, 11, '#fff', C.shade); };
  const arm = (s, e, w) => limb(e, w, 14, 9, C.skin, C.skin2) + limb(s, e, 21, 16, C.ink, C.ink2) + limb(mix(s, e, .06), mix(s, e, .98), 3.5, 3, C.hot) + limb(e, mix(e, w, .3), 16, 14, C.ink, C.ink2) + `<circle cx="${n(w[0])}" cy="${n(w[1])}" r="11" fill="${C.skin}"/>`;
  const HOLES = [3, 4, 5, 4, 3].map((k, i) => Array.from({ length: k }, (_, j) => `<circle cx="${n(68 + (i - 2) * 11)}" cy="${n((j - (k - 1) / 2) * 11)}" r="3.200"/>`).join('')).join('');
  const racket = (w, a) => `<g transform="translate(${n(w[0])} ${n(w[1])}) rotate(${n(a * 180 / Math.PI)}) scale(1.06)"><path d="M-14 -5H30L42 -16C54 -40 104 -38 104 0C104 38 54 40 42 16L30 5H-14Z" fill="${C.hot}"/><path d="M-14 0H30L42 12C58 30 92 28 98 0H104C104 38 54 40 42 16L30 5H-14Z" fill="${C.hot2}"/><g fill="${C.ink}">${HOLES}</g><path d="M-14 -5H14V5H-14Z" fill="#fff"/></g>`;

  function body(P, ra, left) {
    const mid = mix(P[J.shL], P[J.shR], .5), hip = mix(P[J.hipL], P[J.hipR], .5), back = (P[J.shR][0] - P[J.shL][0]) > 0;
    const across = (a, b, w) => { const v = sub(b, a), L = len(v), k = Math.max(L, w) / L / 2, c = mix(a, b, .5); return L < 3 ? [[c[0] - w / 2, c[1]], [c[0] + w / 2, c[1]]] : [[c[0] - v[0] * k, c[1] - v[1] * k], [c[0] + v[0] * k, c[1] + v[1] * k]]; };
    let [sl, sr] = across(P[J.shL], P[J.shR], 62), [hl, hr] = across(P[J.hipL], P[J.hipR], 46); if (sl[0] > sr[0]) [sl, sr] = [sr, sl]; if (hl[0] > hr[0]) [hl, hr] = [hr, hl];
    const pt = q => `${n(q[0])} ${n(q[1])}`, neck = mix(mid, mix(P[J.earL], P[J.earR], .5), .42);
    const torso = `<path d="M${pt(sl)}L${pt(neck)}L${pt(sr)}L${pt(hr)}L${pt(hl)}Z" fill="${C.ink}" stroke="${C.ink}" stroke-width="30" stroke-linejoin="round"/><path d="M${pt(sl)}L${pt(mix(mid, neck, .5))}L${pt(mix(hl, hr, .42))}L${pt(hl)}Z" fill="${C.ink2}" stroke="${C.ink2}" stroke-width="16" stroke-linejoin="round"/>` + `<path d="M${pt(mix(sl, mid, .1))}L${pt(mix(hl, hip, .05))}M${pt(mix(sr, mid, .1))}L${pt(mix(hr, hip, .05))}" stroke="${C.hot}" stroke-width="7"/>`;
    const ear = mix(P[J.earL], P[J.earR], .5), hd = mix(ear, P[0], .15), tilt = ang(sub(hd, mid)) * 180 / Math.PI + 90, side = Math.max(-1, Math.min(1, (P[0][0] - ear[0]) / 14));
    const face = side > 0 ? 1 : -1, turn = Math.abs(side), e1 = `<ellipse cx="${n(face * 27 * (1 - .8 * turn))}" cy="3" rx="5.500" ry="9" fill="${C.skin2}"/>`, e2 = turn < .35 ? `<ellipse cx="${n(-face * 27)}" cy="3" rx="5" ry="8" fill="${C.skin2}"/>` : '';
    const u = sub(neck, mid), L = len(u), cw = [-u[1] / L * 21, u[0] / L * 21], cc = mix(mid, neck, .55), head = limb(mix(mid, neck, .3), mix(neck, hd, .35), 17, 15, C.skin, C.skin2) + `<path d="M${n(cc[0] - cw[0])} ${n(cc[1] - cw[1])}Q${n(cc[0] - u[0] / L * 11)} ${n(cc[1] - u[1] / L * 11)} ${n(cc[0] + cw[0])} ${n(cc[1] + cw[1])}" stroke="#fff" stroke-width="12" stroke-linecap="round" fill="none"/>` + `<g transform="translate(${n(hd[0])} ${n(hd[1])}) rotate(${n(Math.max(-40, Math.min(40, tilt)))})">${e2}<ellipse rx="26" ry="31" fill="${C.skin}"/>${turn > .3 ? `<path d="M0 10L${n(face * 25.5)} 7Q${n(face * 23)} 27 ${n(face * 4)} 32L0 31Z" fill="${C.ink}"/>` : ''}<path d="M-27 2C-31 -28 -15 -38 1 -38C20 -38 31 -26 27 2C25 9 22 11 18 13Q0 21 -18 13C-22 11 -25 9 -27 2Z" transform="translate(${n(-side * 10)} 0)" fill="${C.ink}"/><path d="M-20 -12C-15 -30 -1 -34 11 -31C-2 -26 -11 -17 -15 -3Z" transform="translate(${n(-side * 10)} 0)" fill="${C.ink3}"/>${e1}</g>`;
    const legs = back ? leg(P[J.hipL], P[J.knL], P[J.anL], true) + leg(P[J.hipR], P[J.knR], P[J.anR]) : leg(P[J.hipR], P[J.knR], P[J.anR], true) + leg(P[J.hipL], P[J.knL], P[J.anL]);
    const rk = racket(P[J.wrR], ra), aL = arm(P[J.shL], P[J.elL], P[J.wrL]), aR = arm(P[J.shR], P[J.elR], P[J.wrR]);
    return back ? aL + rk + aR + legs + torso + head : aR + rk + legs + torso + head + aL;
  }
  const stage = `<rect width="1000" height="562" fill="${C.bg}"/><path d="M0 262H1000V562H0Z" fill="#A98FDB"/><path d="M0 262H1000M-190 562L215 262M1190 562L785 262M500 262V330M60 377H940" stroke="#fff" stroke-width="6" fill="none"/><path d="M0 150H1000V262H0Z" fill="${C.ink}" opacity=".13"/><path d="M0 150H1000" stroke="#fff" stroke-width="9"/>`;

  g.swingSVG = (m, f, o = {}) => {
    const hit = o.hit == null ? 36 : o.hit, P = pose(m, f), ra = racketAngle(m, f, hit), face = [P[J.wrR][0] + 72 * Math.cos(ra), P[J.wrR][1] + 72 * Math.sin(ra)], at = k => { const q = ballAt(m, k), d = k - hit; return q && mix(q, face, .85 * Math.exp(-d * d / 3)); }, b = at(f), foot = Math.max(P[J.anL][1], P[J.anR][1]) + 14, cx = (P[J.anL][0] + P[J.anR][0]) / 2, w = Math.abs(P[J.anL][0] - P[J.anR][0]) / 2 + 62;
    const tail = Array.from({ length: 7 }, (_, k) => at(f - (k + 1) * .8)).map((q, k) => q ? `<circle cx="${n(q[0])}" cy="${n(q[1])}" r="${n(13 - k * 1.5)}" fill="${C.hot}" opacity="${n(.42 - k * .055)}"/>` : '').join('');
    const fig = body(P, ra), h = o.hold || 0, js = (o.joint || []).map(j => j === 'racket' ? face : j === 'ball' ? b : P[J[j]]).filter(Boolean);
    const ring = h > 0 ? js.map(q => `<circle cx="${n(q[0])}" cy="${n(q[1])}" r="${n(44 + 26 * (1 - h))}" fill="none" stroke="#fff" stroke-width="15" opacity="${n(h)}"/><circle cx="${n(q[0])}" cy="${n(q[1])}" r="${n(44 + 26 * (1 - h))}" fill="none" stroke="${C.ink}" stroke-width="7" opacity="${n(h)}"/>`).join('') : '';
    const inner = `<ellipse cx="${n(cx)}" cy="${n(foot)}" rx="${n(w)}" ry="17" fill="${C.ink}" opacity=".28"/>${fig}${tail}${b ? `<circle cx="${n(b[0])}" cy="${n(b[1])}" r="15" fill="${C.hot}" stroke="${C.ink}" stroke-width="4"/>` : ''}${ring}`;
    const top = m.top || (m.top = Math.min(...m.kps.map((_, i) => Math.min(...[7, 8].map(j => pose(m, i)[j][1])))) - 125), low = m.low || (m.low = Math.max(...m.kps.slice(8).map((_, i) => Math.max(...[13, 14].map(j => pose(m, i + 8)[j][1])))) + 28), Z = Math.min(1.2, 524 / (low - top)), side = ((ballAt(m, hit) || P[J.wrR])[0] > 500) !== !!o.left, W2 = wide(o.label || '') / 2 + 34;      // العبارة في الجهة الفاضية
    return stage + `<g transform="${o.left ? 'translate(1000 0) scale(-1 1) ' : ''}translate(${500 - 500 * Z} ${n(Math.min(512 - 512 * Z, 544 - low * Z))}) scale(${Z})">${inner}</g>` + (o.label && h > 0 ? `<g opacity="${n(h)}">${text(side ? W2 : 1000 - W2, 60, o.label, wide(o.label))}</g>` : '');
  };

  // الملعب من ورا، نصنا بس: العرض 10 متر والبعد 10 من الشبكة
  const px = (x, y) => { const u = Math.max(-.2, y) / 10, k = 1 / (2.05 - 1.05 * u); return [500 + (x - 5) * 92 * k, 96 + (430 * (k - 1 / 2.05)) / (1 - 1 / 2.05), k]; };
  const line = (...q) => 'M' + q.map(([x, y]) => px(x, y).slice(0, 2).map(n).join(' ')).join('L');
  g.courtSVG = (W, f, o = {}) => {
    const at = i => { const j = Math.max(0, Math.min(W.length - 1, i)), a = W[Math.floor(j)], b = W[Math.min(Math.floor(j) + 1, W.length - 1)]; return a.map((v, k) => (v + (b[k] - v) * (j % 1)) / 100); }, q = at(f), h = o.hold || 0;
    const trail = k => { const s = []; for (let i = 0; i <= f; i += .5) { const p = at(i); s.push([p[2 * k], p[2 * k + 1]]); } return s.length > 1 ? `<path d="${line(...s)}" fill="none" stroke="${k ? C.hot : '#fff'}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round" opacity=".75"/>` : ''; };
    const man = k => { const [x, y, s] = px(q[2 * k], q[2 * k + 1]); return `<g transform="translate(${n(x)} ${n(y)}) scale(${(s * 1.6).toFixed(3)})"><ellipse rx="46" ry="15" fill="${C.ink}" opacity=".35"/><path d="M-22 -2V-46H-4V-2ZM4 -2V-46H22V-2Z" fill="${C.skin}"/><path d="M-23 0V-15H-3V0ZM3 0V-15H23V0Z" fill="#fff"/><path d="M-27 -28V-50H27V-28H3V-38H-3V-28Z" fill="${C.ink3}"/><path d="M-30 -42V-96Q-28 -116 0 -118Q28 -116 30 -96V-42Z" fill="${C.ink}"/><path d="M-30 -42V-96Q-28 -116 -4 -118V-42Z" fill="${C.ink2}"/><path d="M-24 -112V-42M24 -112V-42" stroke="${k ? C.hot : '#fff'}" stroke-width="7"/><ellipse cy="-138" rx="20" ry="24" fill="${C.ink}"/><path d="M-14 -148Q-6 -162 8 -160Q-4 -154 -10 -140Z" fill="${C.ink3}"/></g>`; };
    const [a, b] = [px(q[0], q[1]), px(q[2], q[3])], order = q[1] < q[3] ? [0, 1] : [1, 0];
    return `<rect width="1000" height="562" fill="${C.bg}"/><path d="${line([0, 0], [10, 0], [10, 10], [0, 10])}Z" fill="#A98FDB"/><path d="${line([0, 0], [0, 10], [10, 10], [10, 0])}${line([0, 7], [10, 7])}${line([5, 0], [5, 7])}" stroke="#fff" stroke-width="6" fill="none"/><path d="${line([0, 0], [10, 0])}" stroke="${C.ink}" stroke-width="46" opacity=".16" transform="translate(0 -23)"/><path d="${line([0, 0], [10, 0])}" stroke="#fff" stroke-width="9" transform="translate(0 -46)"/>${trail(0)}${trail(1)}<path d="M${n(a[0])} ${n(a[1])}L${n(b[0])} ${n(b[1])}" stroke="${C.ink}" stroke-width="7" stroke-dasharray="4 16" stroke-linecap="round"/>${order.map(man).join('')}` + (o.label && h > 0 ? `<g opacity="${n(h)}">${text(wide(o.label) / 2 + 24, 56, o.label, wide(o.label))}</g>` : '');
  };
})(typeof window === 'undefined' ? globalThis : window);
