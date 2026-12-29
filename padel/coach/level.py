"""مستواك الرسمي في Playtomic، مثل ما هو في حسابك. ما نقدّر مستوى من الفيديو أبدًا.

الرقم يكتبه اللاعب من تطبيق Playtomic، ونكتب جنبه إنه هو اللي كتبه. الربط المباشر موجود للأندية بس (docs/DECISIONS.md، D-05).
أسماء الفئات من صفحة Playtomic الرسمية "The Playtomic Levels & Algorithm":
https://helpmanager.playtomic.com/hc/en-gb/articles/20563641264145
وتسمية 6 إلى 7 (محترفين) من عرضهم الرسمي للمدربين. الترجمة العربية من عندنا.
"""

from __future__ import annotations

# (من كم، الاسم عندهم، ترجمتنا، الوصف). آخر فئة في صفحتهم تنتهي عند 5.6
BANDS = [
    (0.0, "Initiation", "بداية", "little or no racket sport experience", "بدون خبرة أو بخبرة قليلة في رياضات المضرب"),
    (1.0, "Beginner", "مبتدئ", "new player, still learning the basics", "لاعب جديد يتعلم الأساسيات"),
    (1.5, "Initiation Intermediate", "بداية المتوسط", "getting used to the game", "بدأ يتعود على اللعب"),
    (2.5, "Intermediate", "متوسط", "more developed skills and basic tactics", "مهاراته أفضل ويفهم أساسيات التكتيك"),
    (3.5, "Intermediate High", "متوسط عالي", "more confident, better strategies", "أكثر ثقة وخططه أفضل"),
    (4.5, "Intermediate Advanced", "متوسط متقدم", "skilled, switches between attack and defence", "متمكن وينقل بين الهجوم والدفاع"),
    (5.4, "Competition", "منافسات", "plays tournaments", "يشارك في البطولات"),
]
ADD = {"ar": "ما كتبت مستواك في Playtomic. تلقاه في ملفك عندهم، واكتبه في بياناتك هنا.", "en": "You have not added your Playtomic level. Find it in your Playtomic profile and add it to your details here."}
SKILLS = {"consistency": "الثبات", "decision": "القرار", "glass": "الزجاج", "net": "الشبكة", "overhead": "فوق الراس", "lob": "اللوب"}


def official(profile: dict) -> dict:
    """{ok, source: player, value, name, about} أو {ok: False, why}."""
    v = profile.get("app_level")
    if v is None:
        return dict(ok=False, source="player", why=ADD["ar"])
    out = dict(ok=True, source="player", value=round(float(v), 2), name=None, about=None)
    if v >= 6:
        return out | dict(name=dict(en="Professional", ar="محترفين"))
    if v > 5.6:
        return out                      # Playtomic ما سمّت هالجزء، فما نسميه
    b = [x for x in BANDS if v >= x[0]][-1]
    return out | dict(name=dict(en=b[1], ar=b[2]), about=dict(en=b[3], ar=b[4]))


def shown(lv: dict | None) -> dict:
    """التقارير القديمة فيها مستوى قدّرناه من الفيديو. ما نعرضه."""
    return lv if lv and lv.get("source") == "player" else dict(ok=False, source="player", why=ADD["ar"])


def text(lv: dict) -> str:
    return f"{lv['value']:.2f}".rstrip("0").rstrip(".") if lv["value"] % 1 else f"{lv['value']:.1f}"


def skills(T: dict | None) -> list[dict]:
    """المهارات اللي شفنا منها ضربات كافية نتكلم عنها. بدون درجات."""
    if T is None:
        return []
    n = lambda g: T["groups"].get(g, {}).get("n", 0)
    ok = dict(consistency=T["known"] >= 10, decision=T["sure"] >= 10, glass=n("glass") >= 4, net=n("volley") >= 4, overhead=n("overhead") >= 4, lob=n("lob") >= 3)
    return [dict(key=k, name=v, ok=bool(ok[k])) for k, v in SKILLS.items()]
