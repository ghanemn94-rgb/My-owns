"""شكل ردود المحلل. كل حقل محدود بخيارات عشان نقدر نعدّه ونختبره."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Kind = Literal["serve", "return", "forehand", "backhand", "forehand_volley", "backhand_volley", "bandeja", "vibora", "smash", "lob",
               "bajada", "glass_defense", "dropshot", "other", "not_a_shot"]
Cause = Literal["none", "late_preparation", "contact_late", "contact_low", "stiff_knees", "off_balance", "bad_position", "wrong_choice",
                "too_much_power", "slow_feet", "glass_read", "grip_or_face", "unclear"]
Better = Literal["none", "lob", "bandeja", "deep_volley", "wait_for_glass", "slow_down", "cross_court", "down_the_line", "move_to_net", "stay_back", "leave_to_partner"]

CAUSES = {
    "late_preparation": "تجهيز متأخر للمضرب", "contact_late": "تضرب الكرة متأخر (ورا جسمك)", "contact_low": "تضربها وهي نازلة",
    "stiff_knees": "ركبك واقفة", "off_balance": "تضرب وأنت مو متوازن", "bad_position": "مكانك غلط قبل الضربة", "wrong_choice": "اختيار ضربة غير مناسبة",
    "too_much_power": "قوة زايدة", "slow_feet": "رجولك تتأخر", "glass_read": "قراءة ارتداد الزجاج", "grip_or_face": "وجه المضرب أو المسكة", "unclear": "مو واضح",
}
BETTERS = {
    "lob": "لوب", "bandeja": "بانديخا", "deep_volley": "فولي عميق", "wait_for_glass": "تصبر للزجاج", "slow_down": "تهدّي الكرة",
    "cross_court": "قطرية", "down_the_line": "على الخط", "move_to_net": "تتقدم للشبكة", "stay_back": "تثبت ورا", "leave_to_partner": "تخليها لشريكك",
}


class S(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ShotReview(S):
    n: int = Field(description="رقم الضربة المكتوب على الشريط")
    kind: Kind
    quality: int = Field(description="من 1 إلى 5 حسب سلّم الجودة")
    cause: Cause = Field(description="سبب الضعف أو الخطأ. none إذا الضربة سليمة")
    better: Better = Field(description="خيار أفضل في نفس الموقف. none إذا قراره سليم")
    note: str = Field(description="ملاحظة قصيرة بالعربي عن اللي ظاهر في الصور فقط، بدون أرقام")
    sure: Literal["low", "medium", "high"]


class RallyReview(S):
    shots: list[ShotReview]
    winner: Literal["us", "them", "unknown"]
    ended_by: Literal["me", "partner", "opponent", "unknown"]
    how: Literal["winner", "unforced_error", "forced_error", "unknown"]
    outcome_sure: Literal["low", "medium", "high"]
    highlight: Literal["great_point", "mistake", "better_decision", "none"]
    highlight_shot: int = Field(description="رقم الضربة المقصودة، أو 0")
    comment: str = Field(description="جملة بالعربي عن أهم شيء في النقطة، بدون أرقام")


class Item(S):
    title: str
    text: str
    evidence: list[str] = Field(description="معرّفات ضربات أو نقاط من القائمة تثبت الكلام")


class Priority(S):
    title: str
    why: str = Field(description="ليش هذي أولوية، مع رمز رقم واحد على الأقل إن وجد")
    fix: str = Field(description="كيف يصلحها: توجيه عملي واضح")
    cue: str = Field(description="كلمة أو جملة قصيرة يقولها لنفسه وقت اللعب")
    drills: list[str] = Field(description="معرّفات تمارين من القائمة")
    evidence: list[str]


class Stroke(S):
    kind: Kind
    good: str
    improve: str
    evidence: list[str]


class Talk(S):
    """كلام الكوتش في الفيديو. ينقال بصوت، فلازم يكون سوالف متصلة مو عناوين."""
    good: str = Field(description="أحلى شيء سواه. يكمل بعد «شفت مباراتك،». مثال: وشغلك عند الشبكة حلو. تتقدم بعد اللوب وتثبت مكانك، كمّل عليه.")
    problem: str = Field(description="أول أولوية، جملة وحدة. مثال: بس فيه شيء واحد أبيك تركز عليه: تتأخر في تجهيز المضرب.")
    why: str = Field(description="كم تكررت ووش تسوي فيه. مثال: صارت معك {{cause.late_preparation}} مرات، والكرة تجيك لاصقة في جسمك.")
    fix: str = Field(description="وش المفروض يسوي. مثال: المفروض أول ما تعرف وين رايحة الكرة، لف كتفك على طول.")


class ReportText(S):
    headline: str
    summary: str
    strengths: list[Item]
    priorities: list[Priority]
    strokes: list[Stroke]
    tactics: list[Item]
    partner: str
    fitness: str
    level_reason: str
    talk: Talk | None = None
