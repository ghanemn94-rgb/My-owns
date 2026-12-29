// أزرار اللحظات تفتح المقطع الأصلي قبلها بثانية وببطء
const d = document.getElementById('v'), x = d.querySelector('video'), slow = d.querySelector('[data-rate]');
const rate = r => { x.playbackRate = r; slow.classList.toggle('full', r < 1); };
document.querySelectorAll('[data-at]').forEach(b => b.onclick = () => { d.showModal(); const go = () => { x.currentTime = Math.max(0, b.dataset.at - 1); rate(0.25); x.play().catch(() => {}); }; if (x.readyState) go(); else { x.addEventListener('loadedmetadata', go, { once: true }); x.load(); } });
slow.onclick = () => rate(x.playbackRate < 1 ? 1 : +slow.dataset.rate);
d.querySelector('[data-x]').onclick = () => d.close();
d.addEventListener('close', () => x.pause());
