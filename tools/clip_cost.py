"""تكلفة ووقت تحليل المقطع: python tools/clip_cost.py. يطبع جدول docs/CLIP_COST.md

الأسعار بالدولار، 2026-12-29:
  Claude Opus 5.6: 4 للداخل و20 للخارج لكل مليون (platform.claude.com، قريناها)
  OpenAI gpt-4o-mini-tts: تقريبًا 0.015 للدقيقة. ElevenLabs Multilingual v2: 0.10 لكل 1000 حرف. الاثنين من نتائج بحث، وموقعهم ما ينفتح من هنا
الوقت: مقاس على 4 أنوية بدون كرت شاشة، مقطع حقيقي 15 و30 ثانية. الدقيقة وأكثر تقدير على نفس الخط."""

SAR = 3.75
AI = (8500 * 4 + 2200 * 20) / 1e6           # الداخل من عدّاد التطبيق على مقطع فيه 3 ضربات، والخارج تقدير. ما انقاس على اتصال حقيقي
CAP = 0.35                                  # السقف في padel/clip/ai.py
FILM_MIN, CHARS = 0.9, 500                  # فيلم المقطع مقاس 44 إلى 74 ثانية، والحروف تقدير منه
OPENAI, ELEVEN = 0.015 * FILM_MIN, 0.10 * CHARS / 1000
SERVER = 155 / SAR / (30 * 86400 * 0.25)    # الثانية من سيرفر 155 ريال بالشهر، مشغول ربع الوقت (فرضية)
ONE = 60                                    # أطول مقطع للضربات. الأطول ينقسم


def cost(s: float) -> dict:
    parts = [min(ONE, s - a) for a in range(0, int(s), ONE)]
    work = sum(11 + 2.3 * p + 44 for p in parts)
    base = work * SERVER
    return dict(parts=len(parts), work=work, now=base, ai=base + AI * len(parts), openai=base + (AI + OPENAI) * len(parts), eleven=base + (AI + ELEVEN) * len(parts), most=base + (CAP + ELEVEN) * len(parts))


if __name__ == "__main__":
    print("| المقطع | الوقت | بدون الذكاء (الحين) | مع Claude | مع صوت OpenAI | مع صوت ElevenLabs | أقصى شيء |\n|" + "---|" * 7)
    show = lambda v: f"{v:.3f}$ · {v * SAR:.2f} ريال"
    for name, s, n in (("30 ثانية", 30, 1), ("دقيقة", 60, 1), ("5 دقايق (5 مقاطع)", 300, 1), ("10 دقايق (10 مقاطع)", 600, 1), ("لاعب بالشهر، 10 تحليلات × 30 ثانية", 30, 10)):
        c = cost(s)
        print(f"| {name} | {c['work'] * n / 60:.0f} د | " + " | ".join(show(c[k] * n) for k in ("now", "ai", "openai", "eleven", "most")) + " |")
