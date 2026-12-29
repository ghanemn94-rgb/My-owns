// فحص الكاميرا قبل التصوير: إضاءة ووهج وثبات ووضوح، كله داخل الجوال
const cb = document.getElementById('cam'), cd = document.getElementById('camd'), T = JSON.parse(document.getElementById('say').textContent);
if (navigator.mediaDevices?.getUserMedia) {
  cb.hidden = false;
  const vid = cd.querySelector('video'), ul = cd.querySelector('ul'), cv = document.createElement('canvas'), c = cv.getContext('2d', { willReadFrequently: true });
  let st = null, timer = 0, last = null;
  const line = (ok, t) => { const li = document.createElement('li'); li.className = ok ? 'ok' : 'no'; li.textContent = t; return li; };
  const look = () => {
    if (!vid.videoWidth) return;
    const w = cv.width = 160, h = cv.height = Math.round(160 * vid.videoHeight / vid.videoWidth); c.drawImage(vid, 0, 0, w, h);
    const p = c.getImageData(0, 0, w, h).data, g = new Float32Array(w * h); let sum = 0, hot = 0, diff = 0, edge = 0;
    for (let i = 0; i < g.length; i++) { g[i] = 0.3 * p[4 * i] + 0.59 * p[4 * i + 1] + 0.11 * p[4 * i + 2]; sum += g[i]; hot += g[i] > 252; if (last) diff += Math.abs(g[i] - last[i]); if (i % w) edge += Math.abs(g[i] - g[i - 1]); }
    const n = g.length, light = sum / n, moving = last && diff / n > 7; last = g;
    ul.replaceChildren(line(light >= 60, light >= 60 ? T.okl : T.dark), ...(hot / n > 0.06 ? [line(false, T.glare)] : []), line(!moving, moving ? T.move : T.still), line(edge / n > 2.2, edge / n > 2.2 ? T.oks : T.soft), line(true, T.fit));
  };
  cb.onclick = async () => {
    cd.showModal(); ul.replaceChildren();
    try { st = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment', width: { ideal: 1280 } } }); vid.srcObject = st; await vid.play(); timer = setInterval(look, 500); }
    catch { ul.replaceChildren(line(false, T.no)); }
  };
  document.getElementById('camx').onclick = () => cd.close();
  cd.addEventListener('close', () => { clearInterval(timer); last = null; st?.getTracks().forEach(t => t.stop()); st = null; });
}
