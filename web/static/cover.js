// المقاطع: غلاف وزر، ولما يشتغل يطلع التحكم. بدون السكربت يبقى مشغل المتصفح العادي
document.documentElement.classList.add('js');
document.addEventListener('DOMContentLoaded', () => document.querySelectorAll('.cover').forEach(c => {
  const x = c.querySelector('video'), on = y => { c.classList.toggle('on', y); x.controls = y; };
  x.controls = false;
  c.querySelector('.open').onclick = () => { document.querySelectorAll('.cover.on video').forEach(o => o !== x && o.pause()); on(true); x.focus(); x.play().catch(() => {}); };
  x.addEventListener('ended', () => { if (document.fullscreenElement) document.exitFullscreen(); on(false); });
}));
