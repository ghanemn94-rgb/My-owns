// وجه الكوتش: رسم متجهات يتحرك بأرقام. نفس الملف يستخدمه التقرير (وجه حي) والفيديو (لقطة لقطة).
// p: yaw و pitch من -1 إلى 1، tilt بالدرجات، blink و open و smile من 0 إلى 1، wide من -1 (مدور) إلى 1 (عريض)، brow من -1 إلى 1، look من -1 إلى 1، arm و breath من 0 إلى 1.
(function (g) {
  const n = v => Math.round(v * 10) / 10;
  const C = { skin: '#D9986B', skin2: '#C17F54', skin3: '#E9B188', hair: '#1E1512', hair2: '#33241D', navy: '#0A1440', navy2: '#152263', ball: '#DDF52F', ball2: '#B4CB12', white: '#fff', lip: '#A9574B', mouth: '#3C0F16', tongue: '#C7555A' };

  function mouth(p) {
    const o = Math.max(0, Math.min(1, p.open)), wd = p.wide, s = p.smile, x = 300, y = 487;
    const w = 40 + 11 * wd + 7 * s * (1 - o) - (wd < 0 ? 9 * o : 0), h = 3 + 37 * o * (wd < 0 ? 1.02 : 0.92 - 0.12 * wd), up = 13 * s, top = y - 5 - h * 0.22, bot = y + h * 0.95;
    const shape = `M${n(x - w)} ${n(y - up)}C${n(x - w * 0.55)} ${n(top - 3)} ${n(x - 14)} ${n(top - 3)} ${x} ${n(top - 1)}C${n(x + 14)} ${n(top - 3)} ${n(x + w * 0.55)} ${n(top - 3)} ${n(x + w)} ${n(y - up)}C${n(x + w * 0.72)} ${n(bot)} ${n(x + w * 0.38)} ${n(bot + 3)} ${x} ${n(bot + 3)}C${n(x - w * 0.38)} ${n(bot + 3)} ${n(x - w * 0.72)} ${n(bot)} ${n(x - w)} ${n(y - up)}Z`;
    if (o < 0.07) return `<path d="M${n(x - w)} ${n(y - up)}Q${x} ${n(y + 6 + 13 * s)} ${n(x + w)} ${n(y - up)}" fill="none" stroke="#7C3A33" stroke-width="6.5" stroke-linecap="round"/><path d="M${x - 17} ${y + 17}Q${x} ${y + 23} ${x + 17} ${y + 17}" fill="none" stroke="${C.lip}" stroke-width="6" stroke-linecap="round" opacity=".75"/>`;
    return `<clipPath id="cm"><path d="${shape}"/></clipPath><path d="${shape}" fill="${C.mouth}" stroke="${C.lip}" stroke-width="7" stroke-linejoin="round"/><g clip-path="url(#cm)"><rect x="${n(x - w)}" y="${n(top - 12)}" width="${n(2 * w)}" height="${n(13 + (wd < -0.2 ? 5 : Math.min(12, 5 + h * 0.24)))}" rx="5" fill="#FBF7F0"/><ellipse cx="${x}" cy="${n(bot + 7)}" rx="${n(w * 0.62)}" ry="${n(5 + h * 0.36)}" fill="${C.tongue}"/></g>`;
  }

  function eye(x, p) {
    const c = Math.max(0, Math.min(1, p.blink + 0.05 * p.smile)), lid = -31 + 50 * c, k = x < 300 ? 'a' : 'b', ix = x + 7 * p.look, iy = 366 + 3 * p.pitch;
    return `<clipPath id="ce${k}"><path d="M${x - 31} 368Q${x} 326 ${x + 31} 368Q${x} 396 ${x - 31} 368Z"/></clipPath><g clip-path="url(#ce${k})"><rect x="${x - 34}" y="334" width="68" height="62" fill="#FFFDF8"/><circle cx="${n(ix)}" cy="${n(iy)}" r="18" fill="#4A2A17"/><circle cx="${n(ix)}" cy="${n(iy)}" r="8.5" fill="#120A07"/><circle cx="${n(ix + 6)}" cy="${n(iy - 6)}" r="4.6" fill="#fff"/><rect x="${x - 36}" y="322" width="72" height="19" fill="#000" opacity=".13"/><path d="M${x - 40} 312h80v${n(56 + lid)}q-40 ${n(-16 + 30 * c)} -80 0Z" fill="${C.skin2}"/></g><path d="M${x - 32} ${n(368 + 2 * c)}Q${x} ${n(326 + 61 * c)} ${x + 32} ${n(368 + 2 * c)}" fill="none" stroke="${C.hair}" stroke-width="6" stroke-linecap="round"/>`;
  }

  function brow(x, p) {
    const s = x < 300 ? -1 : 1, y = 322 - 11 * p.brow, i = x - s * 33, o = x + s * 40;
    return `<path d="M${i} ${n(y + 5 + 5 * Math.max(0, -p.brow))}Q${n(x + s * 6)} ${n(y - 17)} ${o} ${n(y + 7)}" fill="none" stroke="${C.hair}" stroke-width="14" stroke-linecap="round"/>`;
  }

  function racket(a) {     // المضرب مرفوع على الكتف، ويتحرك مع الشرح
    let h = '';
    [3, 5, 5, 5, 3].forEach((c, i) => { for (let j = 0; j < c; j++) h += `<circle cx="${n((j - (c - 1) / 2) * 24)}" cy="${-244 + i * 25}" r="7.5"/>`; });
    return `<g transform="translate(${n(112 - 10 * a)} ${n(742 - 74 * a)}) rotate(${n(-13 + 11 * a)})"><path d="M0 -300C-56 -300 -88 -256 -88 -200c0 48 28 82 62 100 8 5 12 12 14 24h24c2-12 6-19 14-24 34-18 62-52 62-100C88 -256 56 -300 0 -300Z" fill="${C.ball}" stroke="${C.navy}" stroke-width="9"/><path d="M-66 -238C-52 -270 -28 -283 0 -284" fill="none" stroke="#fff" stroke-width="8" stroke-linecap="round" opacity=".8"/><g fill="${C.navy}">${h}</g><rect x="-13" y="-80" width="26" height="100" rx="9" fill="${C.navy}"/><path d="M-13 -58l26 9M-13 -40l26 9M-13 -22l26 9" stroke="#4C5CA8" stroke-width="4"/>
<path d="M-84 420C-82 300 -84 96 -34 4L40 6C62 96 66 300 66 420Z" fill="${C.skin}"/><path d="M-84 420C-82 300 -84 96 -34 4L-14 5C-46 100 -46 300 -46 420Z" fill="${C.skin2}"/><rect x="-60" y="58" width="116" height="24" rx="8" transform="rotate(4)" fill="${C.white}"/><rect x="-60" y="66" width="116" height="7" transform="rotate(4)" fill="#1B45D7"/>
<path d="M-38 14C-48 -8 -44 -40 -24 -46C-8 -51 30 -50 40 -36C50 -20 48 4 38 16Z" fill="${C.skin}"/><g fill="${C.skin3}" stroke="${C.skin2}" stroke-width="3"><rect x="-26" y="-50" width="62" height="19" rx="9.5"/><rect x="-28" y="-32" width="66" height="19" rx="9.5"/><rect x="-27" y="-14" width="64" height="18" rx="9"/><rect x="-23" y="3" width="56" height="16" rx="8"/></g><path d="M-36 -6C-46 -26 -34 -46 -16 -40C-4 -36 -6 -20 -16 -14Z" fill="${C.skin3}" stroke="${C.skin2}" stroke-width="3"/></g>`;
  }

  function coach(q) {
    const p = Object.assign({ yaw: 0, pitch: 0, tilt: 0, blink: 0, open: 0, wide: 0, smile: 0.7, brow: 0, look: 0, arm: 0, breath: 0 }, q), y = p.yaw, v = p.pitch, b = p.breath * 5;
    const at = (d, e, s) => `<g transform="translate(${n(y * d)} ${n(v * e)})">${s}</g>`;
    return `<g transform="translate(0 ${n(-b)})">
<path d="M248 520h104v104q-52 50 -104 0Z" fill="${C.skin2}"/><path d="M250 548q50 48 100 0v22q-50 48 -100 0Z" fill="#8F5633" opacity=".55"/>
<path d="M40 1040V840C44 700 78 640 160 618L248 592Q300 652 352 592L440 618C522 640 556 700 560 840V1040Z" fill="${C.navy}"/><path d="M40 1040V840C44 700 78 640 160 618L190 609C140 660 128 740 128 840V1040Z" fill="${C.navy2}"/><path d="M560 1040V840C556 700 522 640 440 618L410 609C460 660 472 740 472 840V1040Z" fill="${C.navy2}"/><path d="M128 632C84 652 62 700 56 770" fill="none" stroke="${C.ball}" stroke-width="9" stroke-linecap="round"/><path d="M472 632C516 652 538 700 544 770" fill="none" stroke="${C.ball}" stroke-width="9" stroke-linecap="round"/>
<path d="M240 590L212 604L262 684L300 652L338 684L388 604L360 590Q300 656 240 590Z" fill="${C.ball}"/><path d="M300 652V728" stroke="${C.navy2}" stroke-width="5"/><circle cx="300" cy="690" r="4.5" fill="${C.ball}"/>
<path d="M232 612C252 700 292 752 330 770" fill="none" stroke="#fff" stroke-width="6"/><path d="M370 612C366 690 350 740 334 770" fill="none" stroke="#fff" stroke-width="6"/><g transform="translate(332 782) rotate(${n(8 + 5 * Math.sin(p.breath * 3))})"><circle r="21" fill="#fff"/><rect x="0" y="-21" width="42" height="17" rx="4" fill="#fff"/><circle r="9" fill="${C.navy}"/></g></g>
<g transform="translate(0 ${n(-b * 1.3)}) rotate(${n(p.tilt)} 300 560)">
${at(-9, -3, `<path d="M150 372c-26 -8 -34 22 -26 50c6 24 22 36 38 28Z" fill="${C.skin2}"/><path d="M450 372c26 -8 34 22 26 50c-6 24 -22 36 -38 28Z" fill="${C.skin2}"/><path d="M140 390q-8 18 6 40M460 390q8 18 -6 40" fill="none" stroke="#9C613A" stroke-width="5" stroke-linecap="round"/>`)}
${at(2, 2, `<path d="M300 176C198 176 148 246 148 346C148 440 178 520 232 556C262 576 338 576 368 556C422 520 452 440 452 346C452 246 402 176 300 176Z" fill="${C.skin}"/><path d="M452 346C452 246 402 176 300 176C380 200 412 270 408 356C404 450 390 520 340 568C350 566 360 561 368 556C422 520 452 440 452 346Z" fill="${C.skin2}" opacity=".6"/>`)}
${at(4, 4, `<path d="M148 332C140 440 172 528 228 562C262 584 338 584 372 562C428 528 460 440 452 332L440 334C438 376 432 402 414 420C392 440 372 432 346 434C322 436 316 446 300 446C284 446 278 436 254 434C228 432 208 440 186 420C168 402 162 376 160 334Z" fill="${C.hair}"/><path d="M178 430C188 500 214 540 246 556C216 520 206 476 204 438Z" fill="${C.hair2}"/>`)}
${at(12, 9, `<path d="M222 478C228 456 262 444 300 450C338 444 372 456 378 478C362 470 330 468 300 472C270 468 238 470 222 478Z" fill="${C.hair}"/><path d="M244 484Q300 462 356 484Q352 528 300 530Q248 528 244 484Z" fill="${C.skin2}"/><path d="M236 482Q266 446 300 458Q334 446 364 482Q332 470 300 474Q268 470 236 482Z" fill="${C.hair}"/>${mouth(p)}`)}
${at(9, 7, `<ellipse cx="204" cy="414" rx="26" ry="14" fill="#E07F5B" opacity=".32"/><ellipse cx="396" cy="414" rx="26" ry="14" fill="#E07F5B" opacity=".26"/>${eye(238, p)}${eye(362, p)}${brow(238, p)}${brow(362, p)}`)}
${at(20, 11, `<path d="M288 356C284 388 268 408 266 424C264 440 284 444 300 444C316 444 336 440 334 424C332 408 316 388 312 356Z" fill="${C.skin3}"/><path d="M266 426C266 442 284 446 300 446C316 446 334 442 334 426C328 434 318 432 312 436C304 441 296 441 288 436C282 432 272 434 266 426Z" fill="${C.skin2}"/><ellipse cx="295" cy="410" rx="6" ry="14" fill="#fff" opacity=".28"/>`)}
${at(5, 2, `<path d="M146 306C138 190 206 132 300 132C394 132 462 190 454 306C410 270 352 260 300 260C248 260 190 270 146 306Z" fill="${C.ball}"/><path d="M454 306C462 190 394 132 300 132C382 150 420 200 418 284C432 290 444 297 454 306Z" fill="${C.ball2}" opacity=".75"/><path d="M300 132V258M220 150C208 184 204 222 206 268M380 150C392 184 396 222 394 268" fill="none" stroke="${C.ball2}" stroke-width="4"/><circle cx="300" cy="134" r="10" fill="${C.ball2}"/><circle cx="300" cy="212" r="27" fill="${C.navy}"/><path d="M279 195C292 204 292 220 279 229M321 195C308 204 308 220 321 229" fill="none" stroke="${C.ball}" stroke-width="5"/>`)}
${at(17, 7, `<path d="M150 300C188 252 246 246 300 246C354 246 412 252 450 300C470 322 440 330 416 318C380 300 342 294 300 294C258 294 220 300 184 318C160 330 130 322 150 300Z" fill="${C.navy}"/><path d="M178 302C214 276 258 268 300 268C342 268 386 276 422 302" fill="none" stroke="#3D51B0" stroke-width="5" stroke-linecap="round"/>`)}
</g>${racket(p.arm)}`;
  }
  g.coachSVG = coach;
})(typeof window === 'undefined' ? globalThis : window);
