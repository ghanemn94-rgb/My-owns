"""أسئلة اللاعب والمباراة. الواجهة تنرسم من نفس القائمة فما يصير اختلاف."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Side = Literal["left", "right"]
Hand = Literal["right", "left"]

INJURIES = {
    "none": "ما فيه",
    "elbow": "الكوع",
    "shoulder": "الكتف",
    "wrist": "المعصم",
    "back": "الظهر",
    "knee": "الركبة",
    "ankle": "الكاحل",
    "calf_achilles": "السمانة أو وتر أكيليس",
}
GOALS = {
    "level_up": "أرفع مستواي",
    "fewer_errors": "أقلل أخطائي",
    "win_more": "أفوز أكثر",
    "technique": "أضبط التكنيك",
    "fitness": "لياقة",
    "tournament": "أجهز لبطولة",
}
RACKETS = {"unknown": "ما أدري", "round": "دائري (تحكم)", "teardrop": "دمعة (متوازن)", "diamond": "ألماسة (قوة)"}
FREQ = {"lt1": "أقل من مرة", "1": "مرة", "2": "مرتين", "3": "3 مرات", "4plus": "4 أو أكثر"}
OTHER_SPORT = {"none": "ما لعبت", "tennis": "تنس", "squash": "سكواش", "table_tennis": "طاولة", "badminton": "ريشة"}


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=40)
    side: Side
    hand: Hand
    started: str | None = None  # YYYY-MM
    weekly: Literal["lt1", "1", "2", "3", "4plus"] | None = None
    other_sport: Literal["none", "tennis", "squash", "table_tennis", "badminton"] | None = None
    has_coach: bool | None = None
    app_level: float | None = Field(default=None, ge=0, le=7)
    age: int | None = Field(default=None, ge=5, le=90)
    height_cm: int | None = Field(default=None, ge=100, le=230)
    weight_kg: float | None = Field(default=None, ge=25, le=250)
    injuries: list[str] = Field(default_factory=list)
    pain_now: bool | None = None
    goal: Literal["level_up", "fewer_errors", "win_more", "technique", "fitness", "tournament"] | None = None
    train_days: int | None = Field(default=None, ge=1, le=7)
    racket: Literal["unknown", "round", "teardrop", "diamond"] | None = None
    minutes: Literal["15", "30", "45", "60"] | None = None          # وقته في التمرين الواحد
    people: Literal["1", "2", "4"] | None = None                    # كم شخص يقدر يتمرن معه، وهو منهم
    court: bool | None = None                                       # عنده ملعب للتمرين

    @field_validator("started")
    @classmethod
    def _started(cls, v: str | None) -> str | None:
        if not v:
            return None
        y, m = (int(x) for x in v.split("-")[:2])
        d = date(y, m, 1)
        if d > date.today() or y < 1970:
            raise ValueError("تاريخ البداية مو صحيح")
        return f"{y:04d}-{m:02d}"

    @field_validator("injuries")
    @classmethod
    def _injuries(cls, v: list[str]) -> list[str]:
        if bad := set(v) - set(INJURIES):
            raise ValueError(f"إصابة غير معروفة: {bad}")
        return sorted(set(v) - {"none"})

    def months_playing(self, today: date | None = None) -> int | None:
        if not self.started:
            return None
        t = today or date.today()
        y, m = map(int, self.started.split("-"))
        return max(0, (t.year - y) * 12 + t.month - m)


class MatchContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["friendly", "competitive", "training"] = "friendly"
    score: str = Field(default="", max_length=60)
    side: Side | None = None  # لو لعب بغير جهته المعتادة
    watch_type: Literal["none", "apple", "garmin", "wearos", "other"] = "none"
    watch_wrist: Literal["racket", "other"] | None = None
    lang: Literal["ar", "en"] = "ar"      # لغة كلام المحلل في التقرير
    consent: bool = False


class ClipContext(BaseModel):
    """مقطع ضربة وحدة. net: وين الشبكة في الصورة (up يعني التصوير من وراك)."""
    model_config = ConfigDict(extra="forbid")

    kind: Literal["clip"] = "clip"
    shot: Literal["auto", "smash", "bandeja", "vibora", "volley"] = "auto"
    net: Literal["up", "down", "left", "right"] = "up"
    lang: Literal["ar", "en"] = "ar"
    consent: bool = False


# (المفتاح، السؤال، النوع، الخيارات، إجباري، توضيح)
PLAYER_QUESTIONS: list[dict] = [
    dict(key="name", label="وش اسمك؟", type="text", required=True, group="الأساس"),
    dict(key="side", label="وين تلعب؟", type="choice", options={"right": "يمين", "left": "يسار"}, required=True, group="الأساس"),
    dict(key="hand", label="بأي يد تلعب؟", type="choice", options={"right": "اليمين", "left": "اليسار"}, required=True, group="الأساس"),
    dict(key="started", label="من متى بديت بادل؟", type="month", group="خبرتك"),
    dict(key="weekly", label="كم مرة تلعب بالأسبوع؟", type="choice", options=FREQ, group="خبرتك"),
    dict(key="other_sport", label="لعبت رياضة مضرب قبل؟", type="choice", options=OTHER_SPORT, group="خبرتك"),
    dict(key="has_coach", label="عندك مدرب؟", type="bool", group="خبرتك"),
    dict(key="app_level", label="مستواك في Playtomic", type="number", min=0, max=7, step=0.01, group="خبرتك",
         help="انسخ الرقم من ملفك في Playtomic. نعرضه مثل ما هو، ونختار به صعوبة تمارينك. ما نقدّر مستوى من الفيديو."),
    dict(key="age", label="كم عمرك؟", type="number", min=5, max=90, step=1, group="جسمك"),
    dict(key="height_cm", label="طولك (سم)", type="number", min=100, max=230, step=1, group="جسمك"),
    dict(key="weight_kg", label="وزنك (كجم)", type="number", min=25, max=250, step=0.5, group="جسمك",
         help="للياقة وحمل التمرين بس."),
    dict(key="injuries", label="عندك إصابة؟", type="multi", options=INJURIES, group="جسمك"),
    dict(key="pain_now", label="تحس بألم حاليًا؟", type="bool", group="جسمك"),
    dict(key="goal", label="وش أهم شيء تبيه؟", type="choice", options=GOALS, group="هدفك"),
    dict(key="train_days", label="كم يوم تقدر تتمرن بالأسبوع؟", type="number", min=1, max=7, step=1, group="هدفك"),
    dict(key="minutes", label="كم دقيقة تقدر تتمرن في المرة؟", type="choice", options={"15": "15", "30": "30", "45": "45", "60": "60"}, group="هدفك"),
    dict(key="people", label="مين يتمرن معك؟", type="choice", options={"1": "لحالي", "2": "معي واحد", "4": "أربعة"}, group="هدفك"),
    dict(key="court", label="عندك ملعب للتمرين؟", type="bool", group="هدفك"),
    dict(key="racket", label="شكل مضربك", type="choice", options=RACKETS, group="هدفك"),
]

MATCH_QUESTIONS: list[dict] = [
    dict(key="kind", label="نوع المباراة", type="choice", options={"friendly": "ودية", "competitive": "تنافسية", "training": "تمرين"}),
    dict(key="score", label="النتيجة (اختياري)", type="text"),
    dict(key="side", label="وين لعبت في هذي المباراة؟", type="choice", options={"right": "يمين", "left": "يسار"}),
    dict(key="watch_type", label="كنت لابس ساعة؟", type="choice",
         options={"none": "لا", "apple": "أبل", "garmin": "Garmin", "wearos": "سامسونج أو Wear OS", "other": "غيرها"}),
    dict(key="watch_wrist", label="على أي يد كانت الساعة؟", type="choice", options={"racket": "يد المضرب", "other": "اليد الثانية"}),
]
