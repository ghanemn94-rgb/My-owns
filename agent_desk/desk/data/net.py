"""طلبات HTTP ببطء مقصود، وبعميل عام لا يحمل أي بيانات شخصية."""
import json
import random
import threading
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (compatible; paper-research/1.0)"
_lock, _last = threading.Lock(), {}


def get(url, headers=None, gap=0.35, tries=5, timeout=30):
    host = url.split("/")[2]
    for k in range(tries):
        with _lock:
            wait = _last.get(host, 0) + gap - time.monotonic()
            _last[host] = time.monotonic() + max(wait, 0)
        if wait > 0:
            time.sleep(wait)
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})}), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 451) or k == tries - 1:
                raise
            after = e.headers.get("Retry-After") or ""
            if after.isdigit() and int(after) <= 60:              # الموقع حدد المهلة بنفسه
                time.sleep(int(after) + 1 + random.random())
                continue
        except OSError:
            if k == tries - 1:
                raise
        time.sleep(min(60, 4 * 2**k) + random.random() * 2)


def get_json(url, **kw):
    return json.loads(get(url, **kw))
