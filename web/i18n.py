"""لغة الصفحة. في القوالب: t('عربي', 'English'). ورسائل الأخطاء المحفوظة بالعربي لها ترجمة هنا."""

from __future__ import annotations

import time
from contextvars import ContextVar

from padel.report import render

LANG: ContextVar[str] = ContextVar("lang", default="ar")
LANGS = {"ar": "العربية", "en": "English"}

EN = {
    # المقطع
    "المقطع أقصر من ثانيتين. صوّر من قبل الضربة لين بعدها.": "The clip is shorter than two seconds. Film from before the shot until after it.",
    "المقطع أطول من ربع ساعة. هنا نحلل ضربة وحدة، وللمباراة الكاملة اختر (مباراة).": "The clip is longer than 15 minutes. This page is for a single shot. For a full match choose Match.",
    "اختر من ثانيتين إلى 60 ثانية.": "Choose between 2 and 60 seconds.",
    "ما قدرنا نقص المقطع. جرب مرة ثانية.": "We could not trim the clip. Try again.",
    "اضغط على نفسك في الصورة أول.": "Tap yourself in the picture first.",
    "ما لقينا شخص في المكان اللي ضغطت عليه. اختر لقطة أنت واضح فيها واضغط على وسط جسمك.": "We found nobody where you tapped. Pick a frame where you are clear and tap the middle of your body.",
    "ما لقينا الضربة لحالنا. حدد لحظة الضربة بنفسك، وتأكد إن نوع الضربة صح.": "We could not find the shot on our own. Mark the moment of contact yourself, and check the shot type.",
    "الفيديو انحذف بعد المدة المختارة. التقرير باقي.": "The video was deleted after the chosen time. The report is still here.",
    "الفيديو مو جاهز": "The video is not ready", "الفيديو مرفوع من قبل": "The video is already uploaded",
    "صار خطأ غير متوقع. جرب مرة ثانية، وإذا تكرر أرسل لنا وقت المحاولة.": "Something unexpected went wrong. Try again, and if it repeats tell us when you tried.",
    "الفيديو أكبر من 20 قيقا.": "The video is larger than 20 GB.", "ما فيه مساحة كافية على الجهاز لهذا الفيديو.": "There is not enough space for this video.",
    "المباراة غير موجودة": "Not found", "اللاعب غير موجود": "Player not found", "التقرير مو جاهز": "The report is not ready",
    "ما قدرنا نقرأ الفيديو. تأكد إن الملف سليم وكامل الرفع.": "We could not read the video. Check that the file is complete.", "الملف ما فيه فيديو.": "This file has no video.", "الفيديو قصير جدًا أو ناقص.": "The video is too short or incomplete.",
    "ما قدرنا نقرأ الفيديو. جرب ملف ثاني أو صدّره من جديد.": "We could not read the video. Try another file or export it again.",
    # المراحل
    "prepare": "Preparing", "analyze": "Analysing", "coach": "Writing the report",
    "نجهز المقطع": "Preparing the clip", "نقيّم التصوير": "Checking the filming", "جاهز للتأكيد": "Ready", "ندور عليك في كل لقطة": "Finding you in every frame", "نرسم حركة جسمك": "Tracing your movement",
    "ندور على الضربة": "Looking for the shot", "ندقق في لحظة الضربة": "Studying the moment of contact", "خلصنا القياس": "Measured", "نكتب تقرير ضربتك": "Writing your report", "نجهز فيديو التصحيح": "Making your correction video", "تقريرك جاهز": "Your report is ready", "بالطابور": "In the queue",
    # أسئلة اللاعب
    "الأساس": "Basics", "خبرتك": "Your experience", "جسمك": "Your body", "هدفك": "Your goal", "نعم": "Yes", "لا": "No", "(مطلوب)": "(required)",
    "وش اسمك؟": "What is your name?", "وين تلعب؟": "Which side do you play?", "يمين": "Right", "يسار": "Left", "بأي يد تلعب؟": "Which hand do you play with?", "اليمين": "Right", "اليسار": "Left",
    "من متى بديت بادل؟": "When did you start padel?", "كم مرة تلعب بالأسبوع؟": "How often do you play each week?", "أقل من مرة": "Less than once", "مرة": "Once", "مرتين": "Twice", "3 مرات": "3 times", "4 أو أكثر": "4 or more",
    "لعبت رياضة مضرب قبل؟": "Have you played another racket sport?", "ما لعبت": "No", "تنس": "Tennis", "سكواش": "Squash", "طاولة": "Table tennis", "ريشة": "Badminton",
    "عندك مدرب؟": "Do you have a coach?", "مستواك في Playtomic": "Your Playtomic level", "انسخ الرقم من ملفك في Playtomic. نعرضه مثل ما هو، ونختار به صعوبة تمارينك. ما نقدّر مستوى من الفيديو.": "Copy the number from your Playtomic profile. We show it as it is and use it to choose how hard your drills are. We never estimate a level from video.",
    "كم عمرك؟": "How old are you?", "طولك (سم)": "Height (cm)", "وزنك (كجم)": "Weight (kg)", "للياقة وحمل التمرين بس.": "Only for training load.",
    "عندك إصابة؟": "Any injury?", "ما فيه": "None", "الكوع": "Elbow", "الكتف": "Shoulder", "المعصم": "Wrist", "الظهر": "Back", "الركبة": "Knee", "الكاحل": "Ankle", "السمانة أو وتر أكيليس": "Calf or Achilles",
    "تحس بألم حاليًا؟": "Are you in pain now?", "وش أهم شيء تبيه؟": "What matters most to you?", "أرفع مستواي": "Raise my level", "أقلل أخطائي": "Make fewer errors", "أفوز أكثر": "Win more", "أضبط التكنيك": "Fix my technique", "لياقة": "Fitness", "أجهز لبطولة": "Prepare for a tournament",
    "كم يوم تقدر تتمرن بالأسبوع؟": "How many days a week can you train?", "كم دقيقة تقدر تتمرن في المرة؟": "How many minutes per session?", "مين يتمرن معك؟": "Who trains with you?", "لحالي": "Just me", "معي واحد": "One partner", "أربعة": "Four of us", "عندك ملعب للتمرين؟": "Do you have a court to train on?",
    "شكل مضربك": "Racket shape", "ما أدري": "Not sure", "دائري (تحكم)": "Round (control)", "دمعة (متوازن)": "Teardrop (balanced)", "ألماسة (قوة)": "Diamond (power)",
}


def t(ar: str, en: str | None = None) -> str:
    return ar if LANG.get() == "ar" else en if en is not None else EN.get(ar, ar)


def both(d: dict) -> str:
    """نص المرجع {ar, en}."""
    return d.get(LANG.get()) or d["ar"]


def day(x: str | float) -> str:
    if LANG.get() == "ar":
        return render.day(x)
    return time.strftime("%-d %b %Y", time.localtime(x) if not isinstance(x, str) else time.strptime(x[:10], "%Y-%m-%d"))


_N = {"clip": ("مقطع واحد", "مقطعين", "مقاطع", "مقطع", "clip"), "shot": ("ضربة وحدة", "ضربتين", "ضربات", "ضربة", "shot"), "time": ("مرة", "مرتين", "مرات", "مرة", "time"), "note": ("ملاحظة", "ملاحظتين", "ملاحظات", "ملاحظة", "thing to work on")}


def num(n: int, of: str) -> str:
    """العدد مع اسمه: مقطع واحد، مقطعين، 5 مقاطع، 12 مقطع."""
    one, two, few, many, en = _N[of]
    if LANG.get() == "en":
        return f"{n} {en}" if n == 1 else f"{n} {'things to work on' if of == 'note' else en + 's'}"
    return one if n == 1 else two if n == 2 else f"{n} {few if 3 <= n % 100 <= 10 else many}"
