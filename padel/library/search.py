"""البحث في المكتبة: نوحد الكتابة العربية، ونفهم أسماء الضربات، وبعدها بحث نصي كامل مجاني داخل SQLite."""

from __future__ import annotations

import re

STOP = set("في من على عن الى إلى مع وش ايش كيف ليش متى وين هل انا أنا انت هو هي لما اذا إذا بس ما مو لو كل هذا هذي اللي الي او أو و يا اني لي عندي ابي ابغى احس حقي حقتي دايم دائما كثير مره مرات اقدر لازم يعني عن بين الفرق the a an of to in on is are my i me it do does how what when why where and or for with can should at be always never most often too very get got have has will just not you your".split())
# كلمات اللاعبين ← كلمة موجودة في المحتوى. بعد التوحيد
LAW = set("قانون قوانين مسموح ممنوع يجوز يحق يحسب تنحسب تحسب نقطه خطا فاول نت legal allowed rule rules illegal fault counts valid let".split())      # يسأل عن القانون. بعد التوحيد
SAME = {
    "كبسه": "سماش", "كبس": "سماش", "سحقه": "سماش", "سماشات": "سماش", "اسمش": "سماش", "smashes": "smash", "remate": "smash", "لوبات": "لوب", "globo": "lob", "بيبورا": "فيبورا", "فايبورا": "فيبورا", "بندخا": "بانديخا", "بانديجا": "بانديخا", "بنديخا": "بانديخا", "tray": "bandeja",
    "سيرف": "ارسال", "ارسل": "ارسال", "سيرفس": "ارسال", "ريترن": "رد", "استقبال": "رد", "جدار": "زجاج", "حيطه": "زجاج", "wall": "glass", "قزاز": "زجاج", "قزازه": "زجاج", "زاويه": "الزاويه", "كورنر": "الزاويه", "corner": "corner",
    "شريكي": "خويك", "خويي": "خويك", "زميلي": "خويك", "partner": "partner", "نت": "شبكه", "net": "net", "كوره": "كوره", "كره": "كوره", "كورتي": "كوره", "ارجع": "ترجع", "دروب": "دروب", "شيكيتا": "تشيكيتا", "خطوات": "خطوه", "حركتي": "حركه",
    "اصابه": "اصاب", "اصابات": "اصاب", "اصابتي": "اصاب", "injury": "injur", "injuries": "injur", "injured": "injur",
}
SHOTS = {  # كلمة في السؤال ← الضربات اللي يقصدها
    "سماش": ("gkb.t.flat_smash", "gkb.t.controlled_smash"), "smash": ("gkb.t.flat_smash", "gkb.t.controlled_smash"), "كيك": ("gkb.t.kick_smash",), "kick": ("gkb.t.kick_smash",),
    "فولي": ("gkb.t.forehand_volley", "gkb.t.backhand_volley"), "volley": ("gkb.t.forehand_volley", "gkb.t.backhand_volley"), "بانديخا": ("gkb.t.bandeja",), "bandeja": ("gkb.t.bandeja",),
    "فيبورا": ("gkb.t.vibora",), "vibora": ("gkb.t.vibora",), "رولو": ("gkb.t.rulo",), "rulo": ("gkb.t.rulo",), "قانتشو": ("gkb.t.gancho",), "gancho": ("gkb.t.gancho",), "باخادا": ("gkb.t.bajada",), "bajada": ("gkb.t.bajada",),
    "لوب": ("gkb.t.forehand_lob", "gkb.t.backhand_lob", "gkb.t.defensive_lob"), "lob": ("gkb.t.forehand_lob", "gkb.t.backhand_lob", "gkb.t.defensive_lob"), "تشيكيتا": ("gkb.t.chiquita",), "chiquita": ("gkb.t.chiquita",),
    "زجاج": ("gkb.t.back_glass", "gkb.t.double_glass"), "glass": ("gkb.t.back_glass", "gkb.t.double_glass"), "زاويه": ("gkb.t.corner_defence", "gkb.t.double_glass"), "corner": ("gkb.t.corner_defence", "gkb.t.double_glass"),
    "ارسال": ("gkb.t.serve",), "serve": ("gkb.t.serve",), "رد": ("gkb.t.return",), "return": ("gkb.t.return",), "فورهاند": ("gkb.t.forehand",), "forehand": ("gkb.t.forehand",), "باكهاند": ("gkb.t.backhand",), "backhand": ("gkb.t.backhand",),
    "خويك": ("gkb.t.partner_sync",), "partner": ("gkb.t.partner_sync",), "النص": ("gkb.t.middle_coverage", "gkb.t.transition_position"), "middle": ("gkb.t.middle_coverage",), "شبكه": ("gkb.t.net_position",), "net": ("gkb.t.net_position",), "دروب": ("gkb.t.drop_shot", "gkb.t.drop_volley"), "drop": ("gkb.t.drop_shot", "gkb.t.drop_volley"),
    "حركه": ("gkb.t.footwork",), "خطوه": ("gkb.t.footwork", "gkb.t.split_step"), "footwork": ("gkb.t.footwork",), "ادافع": ("gkb.t.defensive_position",), "دفاع": ("gkb.t.defensive_position",), "defend": ("gkb.t.defensive_position",),
}


def norm(s: str) -> str:
    s = re.sub("[\u0610-\u061a\u064b-\u065f\u0670\u0640]", "", s.lower())      # الحركات والتطويل
    s = s.translate(str.maketrans("أإآٱىةؤئ", "اااايهوي")).replace("ڤ", "ف")
    return re.sub(r"[^\w\s]|_", " ", s)


def stem(w: str) -> str:
    """نشيل أداة التعريف وحروف الجر الملصوقة بس. الباقي نخليه للبحث ببداية الكلمة."""
    for p in ("وبال", "وال", "بال", "كال", "فال", "ال", "لل"):
        if w.startswith(p) and len(w) - len(p) >= 3:
            return w[len(p):]
    return w


def words(s: str) -> list[str]:
    out = []
    for w in norm(s).split():
        if w in STOP or len(w) < 2 or w[0] == "و" and w[1:] in STOP:
            continue
        w = stem(w)
        if w in STOP:
            continue
        w = SAME.get(w, w)
        if len(w) > 4 and w[-1] == "ي" and w[:-1] in SAME | dict.fromkeys(SHOTS):       # سماشي ← سماش
            w = w[:-1]
        out.append(stem(SAME.get(w, w)))
    return list(dict.fromkeys(out))


def index_text(*parts: str) -> str:
    """نفس معالجة السؤال، عشان الكلمتين يتقابلون."""
    return " ".join(stem(w) for w in norm(" ".join(parts)).split())


def query(ws: list[str]) -> str:
    q = []
    for w in ws:
        w = w.replace('"', "")
        q.append(f'"{w}"' + ("*" if len(w) >= 3 else ""))
        if re.match(r"^[ء-ي]+$", w) and len(w) >= 5:      # صيغة ثانية لنفس الكلمة: أول أربع حروف
            q.append(f'"{w[:4]}"*')
        elif w.isascii() and len(w) >= 6:
            q.append(f'"{w[:5]}"*')
    return " OR ".join(q)


def shots(ws: list[str]) -> list[str]:
    return list(dict.fromkeys(i for w in ws for i in SHOTS.get(w, ())))
