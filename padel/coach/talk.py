"""كلام الكوتش: جمل قصيرة تنبني من التقرير نفسه. ما فيها أي رقم إلا وهو مكتوب في التقرير."""

from __future__ import annotations

import re

MAX_WORDS = 92      # تقريبًا 45 ثانية كلام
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
    """demo: عندنا حركة محترف نعرضها مع الحل، ونسكت بعدها لحظة (hold) عشان تنشاف.
    كل مقطع: kind، text (ينكتب)، say (ينقال)، parts (نفس النص مقسوم لو بينه سكتة)، big (رقم أو كلمة كبيرة)، clip (رقم مقطعك إذا فيه)."""
    x, name = r["text"], r["name"].strip()
    arabic = bool(re.fullmatch(r"[\u0621-\u064a ]{2,20}", name)) and len(name.split()) <= 2
    S = [dict(kind="hello", text=f"هلا {name}! أنا كوتشك الآلي." if arabic else "هلا! أنا كوتشك الآلي.")]
    if x["headline"]:
        S.append(dict(kind="headline", text=_end(x["headline"])))
    if r["level"].get("ok"):
        lo, hi = (f"{r['level'][k]:g}" for k in ("low", "high"))
        S.append(dict(kind="level", text=f"مستواك تقريبًا {lo}." if lo == hi else f"مستواك تقريبًا بين {lo} و{hi}.", big=f"{r['level']['low']:.1f} – {r['level']['high']:.1f}", sub="من 7، تقدير أولي"))
    if x["strengths"]:
        s = x["strengths"][0]
        S.append(dict(kind="good", text=f"أقوى شيء عندك: {_end(s['title'])}", more=_first(s["text"], 9), sub=s["title"], clip=_clip(r, "best")))
    if x["priorities"]:
        p = x["priorities"][0]
        S.append(dict(kind="problem", text=f"وأهم شيء تشتغل عليه: {_end(p['title'])}" + (" شوف وش سويت." if _clip(r, "mistake", p["title"]) else ""), more=_first(p["why"], 9), sub=p["title"], clip=_clip(r, "mistake", p["title"])))
        head = "والمفروض:" if demo else "الحل:"
        S.append(dict(kind="fix", text=f"{head} {_end(p['fix'])}", sub=head.strip("و:"), parts=[head, _end(p["fix"])], hold=1.3 if demo else 0))
        cue = p["cue"].strip(" .!؟«»")
        if cue:
            short = len(cue.split()) <= 4
            S.append(dict(kind="cue", text=f"وقت اللعب، قل لنفسك: {cue}!" if short else f"وعلامة إنك ضبطتها: {cue}.", big=cue + "!" if short else "", sub="قلها لنفسك" if short else "",
                          parts=["وقت اللعب، قل لنفسك:", cue + "!"] if short else None))      # بينها سكتة، والجملة تطلع واضحة
    d = next((d for w in r["plan"]["weeks"] for s in w["sessions"] for d in s["drills"]), None)
    if d:
        S.append(dict(kind="drill", text=f"ابدأ هذا الأسبوع بتمرين: {d['name'].strip(' .؟!')}.", big=f"{d['minutes']} د", sub=d["name"]))
    S.append(dict(kind="bye", text="باقي المقاطع والخطة في تقريرك. بالتوفيق!"))
    _fit(S)
    for s in S:
        s["say"], s["parts"] = spoken(s["text"]), s.get("parts") or [s["text"]]
        s["big"] = s.get("big") or (_big(s["text"]) if s["kind"] in ("good", "problem", "headline") else "")
        s["sub"], s["clip"] = s.get("sub", ""), s.get("clip")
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
