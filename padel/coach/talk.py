"""كلام الكوتش: سوالف متصلة تنبني من التقرير نفسه. ما فيها أي رقم إلا وهو مكتوب في التقرير."""

from __future__ import annotations

import re
from zlib import crc32

from . import level

MAX_WORDS = 92      # تقريبًا 35 ثانية كلام
SAY = dict(         # أكثر من صيغة عشان ما يتكرر نفس الكلام كل تقرير
    good=("وشفت شغلك، وأكثر شيء عجبني: {}.", "وفيها شيء كويس: {}.", "وشغلك فيها كويس، وأحلى شيء: {}."),
    problem=("بس فيه شيء واحد أبيك تركز عليه: {}.", "بس عندك شغلة وحدة بتفرق معك: {}.", "بس أبيك تنتبه لشيء واحد: {}."),
    fix=("الحل سهل: {}.", "وحلها بسيط: {}.", "المفروض تسوي كذا: {}."),
    cue=("قل لنفسك وأنت تلعب: {}!", "وأنت تلعب ذكّر نفسك: {}!", "خلها في بالك وأنت تلعب: {}!"),
    drill=("وهالأسبوع ابدأ بتمرين {}.", "وأول تمرين لك هالأسبوع: {}.", "وابدأ هالأسبوع بتمرين {}."),
    level=("مستواك في بلايتوميك {}.", "ومستواك الحين في بلايتوميك {}.", "ومستواك عندهم في بلايتوميك {}."),
    bye=("يلا، أنتظر مباراتك الجاية!", "المشكلة لو تشتغل عليها، بتنحل. بالتوفيق!", "اشتغل على تمرينك، والمباراة الجاية نشوف الفرق!"),
)
ONES = ["صفر", "واحد", "اثنين", "ثلاثة", "أربعة", "خمسة", "ستة", "سبعة", "ثمانية", "تسعة", "عشرة", "أحد عشر", "اثنا عشر", "ثلاثة عشر", "أربعة عشر",
        "خمسة عشر", "ستة عشر", "سبعة عشر", "ثمانية عشر", "تسعة عشر"]
SHORT = {3: "ثلاث", 4: "أربع", 5: "خمس", 6: "ست", 7: "سبع", 8: "ثمان", 9: "تسع", 10: "عشر"}
TENS = ["", "", "عشرين", "ثلاثين", "أربعين", "خمسين", "ستين", "سبعين", "ثمانين", "تسعين"]
HUNDREDS = ["", "مية", "ميتين", "ثلاثمية", "أربعمية", "خمسمية", "ستمية", "سبعمية", "ثمانمية", "تسعمية"]
UNITS = {"%": "بالمية", "°": "درجة", "م/ث": "متر بالثانية", "م/د": "متر بالدقيقة", "طول/ث": "طول بالثانية", "× طولك": "من طولك", "م": "متر", "ث": "ثانية", "د": "دقيقة"}
FEW = {"متر": "أمتار", "ثانية": "ثواني", "دقيقة": "دقايق", "درجة": "درجات"}
DUAL = {"متر": "مترين", "ثانية": "ثانيتين", "دقيقة": "دقيقتين", "درجة": "درجتين", "مرات": "مرتين", "مرة": "مرتين"}
NUM = re.compile(r"(\d+(?:\.\d+)?)(?:\s*(م/ث|م/د|طول/ث|× طولك|%|°|(?:م|ث|د)(?![\u0621-\u064a])))?(?:\s+(مرات|مرة))?(?=(\s+(?!من |إلى |في |و)[\u0621-\u064a])?)")
BIG = re.compile(r"\d+(?:\.\d+)?(?:%|°|\s*(?:م/ث|م/د|مرات|مرة|م(?![\u0621-\u064a])))?")


def words(n: int) -> str:
    """العدد بالحروف، من صفر إلى تسعة وتسعين ألف."""
    if n >= 1000:
        t, r = divmod(n, 1000)
        head = "ألف" if t == 1 else "ألفين" if t == 2 else f"{SHORT[t]} آلاف" if t in SHORT else f"{words(t)} ألف"
        return f"{head} و{words(r)}" if r else head
    if n >= 100:
        h, r = divmod(n, 100)
        return f"{HUNDREDS[h]} و{words(r)}" if r else HUNDREDS[h]
    if n < 20:
        return ONES[n]
    t, o = divmod(n, 10)
    return f"{ONES[o]} و{TENS[t]}" if o else TENS[t]


def number(s: str) -> str:
    """'4.6' تصير 'أربعة فاصلة ستة'، و'4.5' تصير 'أربعة ونص'."""
    whole, _, frac = s.partition(".")
    frac = frac.rstrip("0")
    if not frac:
        return words(int(whole))
    if frac == "5":
        return f"{words(int(whole))} ونص" if int(whole) else "نص"
    return f"{words(int(whole))} فاصلة " + (f"صفر {words(int(frac[1:]))}" if len(frac) == 2 and frac[0] == "0" else words(int(frac)))


def _say(m: re.Match) -> str:
    s, unit, times = m.group(1), UNITS.get(m.group(2) or "", ""), m.group(3)
    whole = float(s) == int(float(s))
    n, noun = int(float(s)), times or unit.split(" ")[0]
    if whole and (times or noun in FEW):
        rest = unit[len(noun):] if not times else ""
        if n == 1:
            return "مرة وحدة" if times else noun + rest
        if n == 2:
            return DUAL[noun] + rest
        if n in SHORT:
            return f"{ONES[n] if noun == 'متر' else SHORT[n]} {'مرات' if times else FEW[noun]}{rest}"
        return f"{words(n)} {'مرة' if times else noun}{rest}"
    if whole and not unit and n in SHORT and m.group(4):     # "ثلاث مجموعات" مو "ثلاثة مجموعات"
        return SHORT[n]
    return " ".join(x for x in (number(s), unit, times or "") if x)


def spoken(t: str) -> str:
    """النص زي ما ينقال: الأرقام حروف، وبدون رموز ما تنقرأ."""
    t = t.translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٪", "0123456789%"))
    t = re.sub(r"(\d+(?:\.\d+)?)\s*[–-]\s*(\d+(?:\.\d+)?)", r"\1 إلى \2", t)
    t = re.sub(r"(\d),(\d{3})", r"\1\2", re.sub(r"(\d+):(\d\d)", r"\1 د و\2 ث", t))
    t = NUM.sub(_say, t)
    t = re.sub(r"[«»\"()\[\]]", "", t).replace("×", "في").replace("/", " ")
    return re.sub(r"\s+", " ", t).strip()


def _end(t: str) -> str:
    t = t.strip()
    return t if not t or t[-1] in ".!؟" else t + "."


def _first(t: str, n: int = 1) -> str:
    return " ".join(re.split(r"(?<=[.!؟])\s+", _end(t))[:n])


def _big(t: str) -> str:
    m = BIG.search(t)
    return m.group(0).strip() if m else ""


def script(r: dict, demo: bool = False) -> list[dict]:
    """demo: عندنا حركة محترف نعرضها مع الحل.
    كل مقطع: kind، text (ينكتب)، say (ينقال)، join (يكمل نفس نفَس اللي قبله)، big (رقم أو كلمة كبيرة)، clip (رقم مقطعك إذا فيه)."""
    x, name = r["text"], r["name"].strip()
    T, seed = x.get("talk") or {}, crc32(repr((name, x["headline"], [p["title"] for p in x["priorities"]])).encode())
    ready = lambda k, t="": SAY[k][seed // 3 ** list(SAY).index(k) % 3].format(t.strip(" ."))
    if r.get("lang") == "en":       # صوت الكوتش عربي، والتقرير إنجليزي: نقول اللي كتبه المحلل بالعربي بس
        x = dict(x, strengths=[dict(i, title="", text="") for i in x["strengths"][:1] if T.get("good")], priorities=[dict(p, title="", why="", fix=T.get("fix", ""), cue="", of=p["title"]) for p in x["priorities"][:1] if T.get("problem") and T.get("fix")])
    arabic = bool(re.fullmatch(r"[\u0621-\u064a ]{2,20}", name)) and len(name.split()) <= 2
    good, p = next(iter(x["strengths"]), None), next(iter(x["priorities"]), None)
    S = [dict(kind="hello", text=(f"هلا {name}!" if arabic else "هلا!") + " شفت مباراتك" + ("،" if good else "."))]
    if good:
        S.append(dict(kind="good", join=True, text=_end(T.get("good") or ready("good", good["title"])), more="" if T.get("good") else _first(good["text"]), sub=good["title"], clip=_clip(r, "best")))
    if p:
        clip, why = _clip(r, "mistake", p.get("of") or p["title"]), T.get("why", "")
        text = _end(T.get("problem") or ready("problem", p["title"])) + ((" شف هنا، " if why else " شف هنا.") if clip else " " if why else "") + (why and _end(why))
        S.append(dict(kind="problem", text=text if good else text.removeprefix("بس "), more="" if why else _first(p["why"], 3), sub=p["title"], clip=clip))
        S.append(dict(kind="fix", text=_end(T.get("fix") or ready("fix", p["fix"])), sub="المفروض" if demo or clip else "الحل", note=p["fix"].strip(" .")))
        cue = p["cue"].strip(" .!؟«»")
        if cue:
            short = len(cue.split()) <= 4
            S.append(dict(kind="cue", join=True, text=ready("cue", cue) if short else f"وعلامة إنك ضبطتها: {cue}.", big=cue + "!" if short else "", sub="قلها لنفسك" if short else ""))
    d = next((d for w in r["plan"]["weeks"] for s in w["sessions"] for d in s["drills"]), None)
    if d:
        S.append(dict(kind="drill", text=ready("drill", d["name"].strip(" .؟!")), big=f"{d['minutes']} د", sub=d["name"]))
    lv = level.shown(r["level"])
    if lv["ok"]:
        S.append(dict(kind="level", join=bool(d), text=ready("level", f"{lv['value']:g}"), big=level.text(lv), sub="من 7 في Playtomic، مثل ما كتبته"))
    S.append(dict(kind="bye", join=S[-1]["kind"] in ("drill", "level"), text=ready("bye") if p else SAY["bye"][0]))
    _fit(S)
    for s in S:
        s["say"] = spoken(s["text"])
        s["big"] = s.get("big") or (_big(s["text"]) if s["kind"] in ("good", "problem") else "")
        s["sub"], s["clip"], s["join"] = s.get("sub", ""), s.get("clip"), s.get("join", False)
    return S


def _clip(r: dict, kind: str, title: str = "") -> str | None:
    c = [c for c in r["clips"] if c["kind"] == kind and (not title or c["title"] == title)]
    return c[0]["id"] if c else None


def _fit(S: list[dict]) -> None:
    """نضيف الشرح الزايد جملة جملة لين يخلص الوقت. المشكلة قبل نقطة القوة."""
    left = MAX_WORDS - sum(len(spoken(s["text"]).split()) for s in S)
    for k in ("problem", "good"):
        for s in S:
            if s["kind"] != k:
                continue
            for part in re.split(r"(?<=[.!؟])\s+", s.pop("more", "")):
                n = len(spoken(part).split())
                if not part or n > left:
                    break
                s["text"] += " " + part
                left -= n
