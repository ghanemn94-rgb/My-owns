"""تبديل كلمة بكتابتها للصوت. ملف لحاله لأن بيئة الاستوديو تستخدمه بعد."""

import re

A = "\u0621-\u0652\u0670-\u06d3"       # حروف وتشكيل بس. الفاصلة العربية ما تنحسب حرف، وإلا الكلمة اللي قبلها ما تنبدل


def swap(text: str, words: dict[str, str]) -> str:
    """كلمة كاملة بس، ومعها أي سابقة مثل ال والواو والباء. الأطول أول، والكلمة ما تنبدل مرتين."""
    if not words:
        return text
    way = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))

    def put(m: re.Match) -> str:
        head, new = m[1] or "", words[m[2]]
        return head + (" " if head and new[0].isascii() else "") + new

    return re.sub(rf"(?<![{A}])(ال|وبال|بال|وال|ولل|لل|وب|ول|ب|و|ل)?({way})(?![{A}])", put, text)
