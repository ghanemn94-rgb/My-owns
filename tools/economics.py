"""نموذج التكلفة لكل مستخدم. يطبع جداول docs/UNIT_ECONOMICS.md. غيّر الأرقام هنا وشغله: python tools/economics.py

measured: قسناه. price: سعر منشور. guess: فرضية لين يجي استخدام حقيقي."""

SAR = 3.75
IN, OUT = 4.0, 20.0                          # price: Opus 5.6 بالدولار لكل مليون (platform.claude.com، 2026-12-29)
usd = lambda i, o: (i * IN + o * OUT) / 1e6
CLIP_AI = usd(5700, 1800) * SAR              # guess: الداخل من عدّاد التطبيق، والخارج تقدير. ما انقاس على اتصال حقيقي
CLIP_CAP = 0.35 * SAR                        # السقف في padel/clip/ai.py
CHAT_AI = usd(5000, 500) * SAR               # guess
CORE_S = 180                                 # guess: 15 ثانية تصوير. القياس 5 ثواني = تقريبًا 60 ثانية نواة
SERVER_SAR, CORES, BUSY = 155, 4, 0.25       # price من طرف ثالث (Hetzner CPX32 تقريبًا 35.5 يورو) وguess للانشغال
CLIP_GB, KEEP, GB_SAR = 0.02, 6, 0.09        # guess: ميقات المقطع مع فيلمه، وأشهر الحفظ، وسعر الجيجا
FIXED = 60                                   # guess: نطاق ونسخ احتياطي وبريد
ACTIVE, PAYING = 0.40, 0.05                  # guess: من المسجلين
FREE = dict(clips=2, chats=0)                # guess: استخدام فعلي، والحد 3
PAID = dict(clips=8, chats=20)               # guess
PRICE = 29                                   # فرضية سعر Player
FEE = lambda p: p * 0.0225 + 1               # price من طرف ثالث (PayTabs)، والاشتراك من الموقع مو من المتجر


def month(n: int, clip: float = CLIP_AI) -> dict:
    paying = round(n * PAYING)
    active = max(round(n * ACTIVE), paying)
    free = active - paying
    clips = free * FREE["clips"] + paying * PAID["clips"]
    chats = free * FREE["chats"] + paying * PAID["chats"]
    servers = max(1, -(-clips * CORE_S // int(CORES * 86400 * 30 * BUSY)))
    c = dict(ai=clips * clip + chats * CHAT_AI, server=servers * SERVER_SAR, store=clips * CLIP_GB * KEEP * GB_SAR, fixed=FIXED, fees=paying * FEE(PRICE))
    total = sum(c.values())
    return dict(n=n, active=active, free=free, paying=paying, clips=clips) | c | dict(total=total, per=total / active, rev=paying * PRICE, net=paying * PRICE - total)


if __name__ == "__main__":
    print(f"مقطع: {CLIP_AI:.2f} ريال، وأقصاه {CLIP_CAP:.2f}. سؤال للكوتش: {CHAT_AI:.2f}. "
          f"مجاني بالشهر: {FREE['clips'] * CLIP_AI:.2f}. مشترك بالشهر: {PAID['clips'] * CLIP_AI + PAID['chats'] * CHAT_AI:.2f}\n")
    print("| مسجل | نشط | مجاني | مشترك | مقاطع | الذكاء | السيرفر | التخزين | ثابت | الدفع | المجموع | لكل نشط | الدخل | الصافي |\n|" + "---|" * 14)
    for n in (50, 100, 500, 1000, 5000, 10000, 100000):
        m = month(n)
        print("| " + " | ".join(f"{m[k]:,.0f}" if k != "per" else f"{m[k]:.2f}" for k in ("n", "active", "free", "paying", "clips", "ai", "server", "store", "fixed", "fees", "total", "per", "rev", "net")) + " |")
