"""نت بطيء ويتقطع قدام التطبيق، لتجربة الرفع: python tools/slow_net.py 9001 8000 --mbs 4 --cut 20 --down 6 --hang 45

كل فترة cut ينقطع كل شيء مدة down، وكل فترة hang تسكت الاتصالات بدون ما تنقفل، مثل VPN يعيد تشغيل نفسه."""
import argparse
import asyncio
import time

p = argparse.ArgumentParser()
p.add_argument("listen", type=int)
p.add_argument("to", type=int)
p.add_argument("--mbs", type=float, default=0, help="ميقا بالثانية، 0 بدون حد")
for k in ("cut", "down", "hang"):
    p.add_argument(f"--{k}", type=float, default=0)
a = p.parse_args()
open_, dead = set(), set()
off, free = False, 0.0


async def copy(r, w, up):
    global free
    while b := await r.read(65536):
        if w in dead:       # ساكت: نبلع البايتات وما نرد
            await asyncio.sleep(3600)
        if up and a.mbs:
            free = max(free, time.monotonic()) + len(b) / a.mbs / 1e6
            await asyncio.sleep(max(0, free - time.monotonic()))
        w.write(b)
        await w.drain()


async def one(r, w):
    if off:
        w.transport.abort()
        return
    r2, w2 = await asyncio.open_connection("127.0.0.1", a.to)
    pair = {w, w2}
    open_.update(pair)
    try:
        await asyncio.wait([asyncio.create_task(copy(r, w2, True)), asyncio.create_task(copy(r2, w, False))], return_when=asyncio.FIRST_COMPLETED)
    except OSError:
        pass
    for x in pair:
        open_.discard(x)
        x.close()


async def trouble(every, what):
    while every:
        await asyncio.sleep(every)
        await what()


async def cut():
    global off
    off = True
    print("cut", len(open_), flush=True)
    for w in list(open_):
        w.transport.abort()
    await asyncio.sleep(a.down)
    off = False


async def hang():
    print("hang", len(open_), flush=True)
    dead.update(open_)


async def main():
    s = await asyncio.start_server(one, "127.0.0.1", a.listen)
    async with s:
        await asyncio.gather(s.serve_forever(), trouble(a.cut, cut), trouble(a.hang, hang))

asyncio.run(main())
