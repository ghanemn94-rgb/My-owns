"""محلل وهمي: يرد بنفس شكل Claude بدون نت ولا تكلفة."""

import re

from padel.coach.claude import Budget
from padel.coach.schema import Item, Priority, RallyReview, ReportText, ShotReview, Stroke

KINDS = ["forehand", "glass_defense", "forehand_volley", "bandeja", "lob"]


class FakeClaude:
    def __init__(self):
        self.budget, self.calls = Budget(6), 0

    def ask(self, system, content, schema, *a, **k):
        self.calls += 1
        txt = "\n".join(c["text"] for c in content if c["type"] == "text")
        if schema is RallyReview:
            n = int(re.search(r"من #1 إلى #(\d+)", txt).group(1))
            c = self.calls
            return RallyReview(shots=[ShotReview(n=i + 1, kind=KINDS[(i + c) % 5], quality=2 + (i + c) % 3, cause="late_preparation" if (i + c) % 3 == 0 else "none", better="lob" if (i + c) % 4 == 0 else "none",
                                                 note="تجهيزك تأخر والكرة قربت من جسمك", sure="high") for i in range(n)],
                               winner="us" if c % 2 else "them", ended_by="me" if c % 3 == 0 else "opponent", how="unforced_error" if c % 2 else "winner", outcome_sure="high",
                               highlight=["great_point", "mistake", "better_decision"][c % 3], highlight_shot=1, comment="نقطة طويلة ووصلت الشبكة متأخر")
        ids = list(dict.fromkeys(re.findall(r"\bs\d{7}\b", txt)))
        rs = list(dict.fromkeys(re.findall(r"\br\d{5}\b", txt)))
        return ReportText(headline="شغلك على الشبكة زين، وتجهيزك يتأخر", summary="تقضي عند الشبكة {{me.net_pct}} من وقتك، والمحترف في جهتك {{pro.net_pct}}. أهم شيء يرفع مستواك هو التجهيز البدري.",
                          strengths=[Item(title="حضور عند الشبكة", text="تتقدم بعد اللوب الناجح وتثبت مكانك.", evidence=rs[:2]), Item(title="هدوء بعد الزجاج", text="تنتظر الكرة تنزل وترجعها عميقة.", evidence=ids[1:3])],
                          priorities=[Priority(title="جهّز المضرب بدري", why="تكرر تأخر التجهيز {{cause.late_preparation}} مرات، والكرة تجيك قريبة من جسمك.", fix="لف كتفك أول ما تعرف جهة الكرة.", cue="لف بدري", drills=["shadow_prep"], evidence=ids[:3]),
                                      Priority(title="اختر اللوب وأنت مضغوط", why="ضربت بقوة وأنت راجع لورا.", fix="ارفع الكرة عالية وعميقة وتقدم مع شريكك.", cue="مضغوط؟ لوب", drills=["lob_pressure"], evidence=ids[3:5])],
                          strokes=[Stroke(kind="forehand", good="تماس قدام الجسم.", improve="انزل ركبتك أكثر.", evidence=ids[:1]), Stroke(kind="lob", good="", improve="ارفعها أعلى فوق الخصم.", evidence=ids[2:3])],
                          tactics=[Item(title="بعد الإرسال", text="تتأخر في التقدم للشبكة.", evidence=rs[1:3])], partner="تتحركون سوا أغلب الوقت.", fitness="حركتك ثابتة من البداية للنهاية.", level_reason="ثباتك جيد، والتجهيز يحدّك.")
