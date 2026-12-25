// وجه الكوتش: ملصق بظلال قاسية، يتحرك بأرقام. نفس الملف يستخدمه التقرير (وجه حي) والفيديو (لقطة لقطة).
// yaw و pitch من -1 إلى 1، tilt بالدرجات، blink و open و smile من 0 إلى 1، wide من -1 (مدور) إلى 1 (عريض)، brow من -1 إلى 1، look من -1 إلى 1، arm و breath من 0 إلى 1.
(function (g) {
  const n = v => Math.round(v * 10) / 10, lim = v => Math.max(0, Math.min(1, v));
  const C = { ink: '#2A0F33', ink2: '#4B2059', ink3: '#6E3A86', skin1: '#F4BE97', skin2: '#D98F66', skin3: '#A2543F', skin4: '#7A3630', lip: '#B9604D', mouth: '#1B0820', tongue: '#A8473F', hot: '#DDF23F', hot2: '#A9BF1E', white: '#fff', shade: '#D9CDEB' };
  const FACE = 'M208 226C204 290 214 336 240 368C260 394 284 408 300 408C316 408 340 394 360 368C386 336 396 290 392 226C392 158 352 122 300 122C248 122 208 158 208 226Z';
  const MESH = [4, 5, 6, 6, 5, 4].map((m, i) => Array.from({ length: m }, (_, j) => `<circle cx="${n((j - (m - 1) / 2) * 23)}" cy="${-262 + i * 25}" r="7"/>`).join('')).join('');

  const racket = p => `<g transform="translate(${n(446 + 5 * p.arm)} ${n(528 - 26 * p.arm)}) rotate(${n(27 - 12 * p.arm)})"><path d="M0 -318C62 -318 98 -268 98 -206C98 -150 70 -108 32 -84L20 -56V90H-20V-56L-32 -84C-70 -108 -98 -150 -98 -206C-98 -268 -62 -318 0 -318Z" fill="${C.hot}"/><path d="M0 -318C62 -318 98 -268 98 -206C98 -150 70 -108 32 -84L20 -56V90H0V-90C44 -100 78 -150 78 -206C78 -262 48 -306 0 -318Z" fill="${C.hot2}"/><path d="M0 -300C52 -300 82 -258 82 -206C82 -160 58 -122 24 -100H-24C-58 -122 -82 -160 -82 -206C-82 -258 -52 -300 0 -300Z" fill="none" stroke="#fff" stroke-width="6"/><g fill="${C.ink}">${MESH}</g><path d="M-20 -40H20V90H-20Z" fill="#fff"/></g>`;

  const body = `<path d="M36 1060V760C38 640 52 566 112 530C168 502 222 492 240 446H360C378 492 432 502 488 530C548 566 562 640 564 760V1060Z" fill="${C.ink}"/><path d="M36 1060V760C38 640 52 566 112 530C142 515 176 505 202 490C150 540 122 620 118 760V1060Z" fill="${C.ink2}"/>
<path d="M112 530C168 502 206 496 226 474L236 492C206 520 166 528 128 552C84 580 66 650 64 760V1060H48V760C48 650 62 562 112 530Z" fill="${C.hot}"/><path d="M488 530C432 502 394 496 374 474L364 492C394 520 434 528 472 552C516 580 534 650 536 760V1060H552V760C552 650 538 562 488 530Z" fill="${C.hot2}"/>
<path d="M238 352H362V470C350 520 318 548 300 556C282 548 250 520 238 470Z" fill="${C.skin2}"/><path d="M362 372V470C350 520 318 548 300 556C304 500 292 440 246 402C300 420 340 402 362 372Z" fill="${C.skin3}"/>
<path d="M238 440C222 452 212 470 208 492L286 610L300 566C270 540 246 500 238 440Z" fill="#fff"/><path d="M362 440C378 452 388 470 392 492L314 610L300 566C330 540 354 500 362 440Z" fill="${C.shade}"/><path d="M300 566V1060" stroke="${C.ink3}" stroke-width="5"/><path d="M294 610h12v26h-12z" fill="#fff"/>`;

  const ears = `<path d="M210 236C194 226 186 246 194 270C199 288 210 296 218 288Z" fill="${C.skin2}"/><path d="M390 236C406 226 414 246 406 270C401 288 390 296 382 288Z" fill="${C.skin3}"/><path d="M203 246q-6 14 4 30" stroke="${C.skin3}" stroke-width="4" fill="none"/>`;
  const planes = `<path d="M214 236C214 190 240 168 292 166C312 176 312 200 304 220C300 238 304 262 302 282C286 300 262 316 236 308C220 288 214 262 214 236Z" fill="${C.skin1}"/><path d="M350 160C344 184 354 206 344 220C354 232 354 248 344 258C336 268 350 286 352 304C354 340 336 372 316 406C346 392 396 336 392 226C392 196 376 172 350 160Z" fill="${C.skin3}"/>`;
  const hair = `<path d="M203 240C196 200 198 160 226 132C250 104 340 98 372 128C402 154 404 200 397 240L387 240C387 216 383 200 372 186C352 178 334 184 310 176C284 168 254 172 234 186C222 200 216 216 213 240Z" fill="${C.ink}"/><path d="M203 240C197 206 197 172 214 146C224 150 226 166 222 186C216 204 214 220 213 240ZM397 240C403 206 403 172 386 146C378 150 376 166 378 186C384 204 386 220 387 240Z" fill="${C.ink2}"/><path d="M228 136C252 108 300 102 338 110C300 112 262 126 240 158C230 164 222 150 228 136Z" fill="${C.ink3}"/>`;
  const nose = `<path d="M302 232C306 262 316 282 322 296C320 308 308 310 300 312C304 300 300 262 302 232Z" fill="${C.skin3}"/><path d="M277 298C280 309 291 306 300 312C309 306 320 309 323 298C316 316 308 314 300 318C292 314 284 316 277 298Z" fill="${C.skin4}"/><path d="M294 236C292 262 292 280 288 296" stroke="#FFDCC2" stroke-width="6" stroke-linecap="round" fill="none"/>`;

  function jaw(p) {      // اللحية والفم سوا: الفم فتحة في اللحية، تنزل مع الكلام
    const o = lim(p.open), d = 27 * o, x = 300, w = 32 + 7 * p.wide + 4 * p.smile * (1 - o) - (p.wide < 0 ? 5 * o : 0), y = 341 - 5 * (p.smile - 0.6), b = n(414 + d * 0.7), l = n(x - w), r = n(x + w), low = n(364 + d);
    const beard = `<path fill-rule="evenodd" d="M205 232C203 292 212 338 236 370C258 398 284 ${b} 300 ${b}C316 ${b} 342 398 364 370C388 338 397 292 395 232L385 232C384 262 380 292 366 310C352 322 340 318 330 322C320 315 308 315 300 321C292 315 280 315 270 322C260 318 248 322 234 310C220 292 216 262 215 232ZM${l} ${n(y)}C${n(x - w * 0.6)} 334 292 334 300 337C308 334 ${n(x + w * 0.6)} 334 ${r} ${n(y)}C${r} ${n(356 + d)} ${n(x + w * 0.56)} ${low} 300 ${low}C${n(x - w * 0.56)} ${low} ${l} ${n(356 + d)} ${l} ${n(y)}Z" fill="${C.ink}"/><path d="M205 232C203 292 212 338 236 370C246 384 258 394 270 402C246 376 228 344 224 306C218 288 216 262 215 232Z" fill="${C.ink3}"/>`;
    const lip = `<path d="M${n(x - w * 0.74)} ${n(346 + d)}Q300 ${n(354 + d)} ${n(x + w * 0.74)} ${n(346 + d)}Q${n(x + w * 0.56)} ${n(361 + d)} 300 ${n(361 + d)}Q${n(x - w * 0.56)} ${n(361 + d)} ${n(x - w * 0.74)} ${n(346 + d)}Z" fill="${C.lip}"/>`;
    if (d < 2) return `${beard}${lip}<path d="M${l} ${n(y)}C${n(x - w / 2)} ${n(347 + 2 * p.smile)} ${n(x + w / 2)} ${n(347 + 2 * p.smile)} ${r} ${n(y)}" stroke="${C.ink}" stroke-width="4" stroke-linecap="round" fill="none"/>`;
    const a = n(x - w * 0.88), c = n(x + w * 0.88), hole = `M${a} ${n(y + 1)}Q300 337 ${c} ${n(y + 1)}C${n(x + w * 0.84)} ${n(350 + d)} ${n(x + w * 0.44)} ${n(357 + d)} 300 ${n(357 + d)}C${n(x - w * 0.44)} ${n(357 + d)} ${n(x - w * 0.84)} ${n(350 + d)} ${a} ${n(y + 1)}Z`, t = n(Math.min(10, 4 + d * 0.3));
    return `${beard}<clipPath id="cm"><path d="${hole}"/></clipPath><path d="${hole}" fill="${C.mouth}"/><g clip-path="url(#cm)"><ellipse cx="300" cy="${n(361 + d)}" rx="${n(w * 0.55)}" ry="${n(4 + d * 0.4)}" fill="${C.tongue}"/><path d="M${a} 334H${c}V${n(340 + t * 0.6)}Q300 ${n(343 + t)} ${a} ${n(340 + t * 0.6)}Z" fill="#fff"/></g>${lip}`;
  }

  function eye(s, p) {     // s: -1 اليسار و1 اليمين في الصورة
    const c = lim(p.blink), x = 300 + s * 35.5, i = s < 0 ? 'a' : 'b', top = n(229 + 30 * c), iris = n(x + s * 0.5 + 6 * p.look), iy = n(246 + 2 * p.pitch);
    const sock = s < 0 ? `<path d="M238 232C250 222 276 224 288 234C290 250 282 258 266 260C250 260 240 250 238 232Z" fill="${C.skin2}"/>` : `<path d="M314 234C326 224 350 222 362 232C360 250 350 260 334 260C320 258 312 250 314 234Z" fill="${C.skin3}"/>`;
    const shape = `M${n(x - 19)} 247.500Q${n(x)} ${top} ${n(x + 19)} 247.500Q${n(x)} 259 ${n(x - 19)} 247.500Z`;
    return `${sock}<clipPath id="ce${i}"><path d="${shape}"/></clipPath><path d="${shape}" fill="${s < 0 ? '#fff' : '#EAD9D2'}"/><g clip-path="url(#ce${i})"><circle cx="${iris}" cy="${iy}" r="8" fill="${C.ink}"/><circle cx="${n(iris - 2.5)}" cy="${n(iy - 3)}" r="2.300" fill="#fff"/></g><path d="M${n(x - 21)} 248Q${n(x)} ${n(226 + 29 * c)} ${n(x + 21)} 248Q${n(x)} ${n(235 + 25 * c)} ${n(x - 21)} 248Z" fill="${C.ink}" stroke="${C.ink}" stroke-width="1.500"/>`;
  }
  const brow = (s, p) => `<path transform="translate(0 ${n(-7 * p.brow)}) rotate(${n(-s * 7 * Math.min(0, p.brow) - s * 2 * Math.max(0, p.brow))} ${300 + s * 38} 220)" d="${s < 0 ? 'M234 226C246 210 272 208 290 220L288 230C270 220 250 222 238 232Z' : 'M366 226C354 210 328 208 310 220L312 230C330 220 350 222 362 232Z'}" fill="${C.ink}"/>`;

  g.coachSVG = q => {
    const p = { yaw: 0, pitch: 0, tilt: 0, blink: 0, open: 0, wide: 0, smile: 0.6, brow: 0, look: 0, arm: 0, breath: 0, ...q }, b = 4 * p.breath;
    const at = (x, y, s) => `<g transform="translate(${n(p.yaw * x)} ${n(p.pitch * y)})">${s}</g>`;
    return `<g transform="translate(0 ${n(-b)})">${racket(p)}${body}</g><g transform="translate(0 ${n(-b * 1.3)}) rotate(${n(p.tilt)} 300 440)">${at(-4, -2, ears)}${at(1, 1, `<path d="${FACE}" fill="${C.skin2}"/>`)}${at(3, 3, planes)}${at(2.5, 3, jaw(p))}${at(6, 4, eye(-1, p) + eye(1, p) + brow(-1, p) + brow(1, p))}${at(10, 6, nose)}${at(3, 1, hair)}</g>`;
  };
})(typeof window === 'undefined' ? globalThis : window);
