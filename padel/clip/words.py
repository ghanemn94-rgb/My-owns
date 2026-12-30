"""جمل تقرير المقطع بالعربي والإنجليزي. كلام التدريب نفسه من padel/knowledge."""

from __future__ import annotations

SHOT = {"smash": dict(ar="السماش", en="Smash"), "bandeja": dict(ar="البانديخا", en="Bandeja"), "vibora": dict(ar="الفيبورا", en="Vibora"), "volley": dict(ar="الفولي", en="Volley"), "ground": dict(ar="ضربة أرضية", en="Groundstroke")}
MAYBE = {"smash": dict(ar="غالبًا سماش", en="Probably a smash"), "bandeja": dict(ar="غالبًا بانديخا", en="Probably a bandeja"), "vibora": dict(ar="غالبًا فيبورا", en="Probably a vibora"), "volley": dict(ar="غالبًا فولي", en="Probably a volley"), "ground": dict(ar="غالبًا ضربة أرضية", en="Probably a groundstroke")}
# ليش قلنا هالنوع
SIGN = {
    "ball_place": dict(smash=dict(ar="ضربت الكرة وهي فوقك", en="You met the ball above you"), bandeja=dict(ar="ضربت الكرة على جنبك، مو فوق راسك", en="You met the ball beside you, not above your head")),
    "arm_place": dict(smash=dict(ar="ذراعك كانت لفوق وقت الضربة", en="Your arm pointed up at contact"), bandeja=dict(ar="ذراعك كانت على جنبك وقت الضربة", en="Your arm was out to the side at contact")),
    "finish_across": dict(ar="يدك كملت عرض جسمك بعد الضربة", en="Your hand carried on across your body"), "finish_down": dict(ar="يدك نزلت لتحت بعد الضربة", en="Your hand came down after the shot"),
    "jump": dict(ar="نطيت وقت الضربة", en="You jumped into the shot"), "short_swing": dict(ar="حركة يدك قبل الضربة كانت قصيرة", en="Your hand moved only a little before the shot"),
    "long_swing": dict(ar="سحبت يدك مسافة طويلة قبل الضربة", en="You took a long swing before the shot"), "forehand_side": dict(ar="من جهة الفورهاند", en="On the forehand side"), "backhand_side": dict(ar="من جهة الباكهاند", en="On the backhand side"),
}
# وش اللي كان بيخلينا نتأكد
NEED = {
    "racket_path": dict(ar="ما نشوف كيف مر المضرب على الكرة ولفّها، وهذا اللي يفرق الفيبورا", en="We cannot see how the racket went around the ball or its spin, and that is what sets a vibora apart"),
    "ball": dict(ar="الكرة ما بانت بوضوح وقت الضربة", en="The ball was not clear at contact"), "view": dict(ar="زاوية التصوير ما تبين مكان الكرة منك", en="This camera angle does not show where the ball was from you"),
    "bounce": dict(ar="ما نعرف هل الكرة نطت قبل الضربة", en="We do not know if the ball bounced before the shot"),
}
STEPS = {"ready": dict(ar="الوقفة", en="Ready"), "move": dict(ar="التحرك", en="Moving"), "prepare": dict(ar="التجهيز", en="Preparing"), "load": dict(ar="ثني الركب", en="Loading"), "swing": dict(ar="التسريع", en="Swing"),
         "contact": dict(ar="الضربة", en="Contact"), "finish": dict(ar="تكملة الحركة", en="Follow-through"), "recover": dict(ar="الرجوع", en="Recovery")}
PHASE = {"prep": dict(ar="التجهيز", en="Preparation"), "contact": dict(ar="لحظة الضربة", en="Contact"), "finish": dict(ar="بعد الضربة", en="After the shot")}
# المؤشر: (لما يكون سليم، لما يكون ملاحظة، اسمه لما ما نقدر نحكم)
CHECK = {
    "not_side_on": dict(ar=("لفيت كتوفك على الجنب قبل الضربة", "كتوفك بقت مواجهة للشبكة قبل الضربة", "لف الكتوف"),
                        en=("You turned your shoulders side-on before the shot", "Your shoulders stayed facing the net before the shot", "Shoulder turn")),
    "no_free_hand": dict(ar=("رفعت يدك الثانية وأنت تجهز", "يدك الثانية بقت تحت كتفك وأنت تجهز", "اليد الثانية"),
                         en=("Your free hand went up as you prepared", "Your free hand stayed below your shoulder as you prepared", "Free hand")),
    "late_racket": dict(ar=("يد المضرب كانت مرفوعة بدري", "يد المضرب بقت تحت نص جذعك لين قربت الضربة", "رفع يد المضرب"),
                        en=("Your racket hand was up early", "Your racket hand stayed in the lower half of your trunk until just before the shot", "Raising the racket hand")),
    "wide_contact": dict(ar=("ذراعك كانت لفوق وقت الضربة", "ذراعك كانت على الجنب أكثر من فوق", "اتجاه ذراعك وقت الضربة"),
                         en=("Your arm was pointing up at contact", "Your arm was out to the side more than up", "Arm direction at contact")),
    "missed_ball": dict(ar=("المضرب لمس الكرة", "المضرب ما لمس الكرة", "لمس الكرة"), en=("The racket met the ball", "The racket missed the ball", "Meeting the ball")),
    "one_leg": dict(ar=("ما رفعت رجلك فوق بعد الضربة", "نزلت على رجل وحدة والثانية مرفوعة فوق", "نزولك بعد الضربة"),
                    en=("You kept both feet low after the shot", "You landed on one leg with the other high up", "Landing after the shot")),
    "off_balance": dict(ar=("ما انحنى جسمك بعد الضربة", "جسمك انحنى كثير بعد الضربة وما نزلت متوازن", "توازنك بعد الضربة"),
                        en=("Your body did not bend over after the shot", "Your body bent over after the shot and you did not land balanced", "Balance after the shot")),
    "chest_open": dict(ar=("كتوفك بقت على الجنب لين الضربة", "كتوفك صارت مواجهة للشبكة قبل ما تلمس الكرة", "لفة الكتوف وقت الضربة"),
                       en=("Your shoulders stayed side-on until contact", "Your shoulders already faced the net when you met the ball", "Shoulder turn at contact")),
    "above_head": dict(ar=("الكرة كانت على جنبك", "الكرة كانت فوق راسك، ومكانها على جنبك", "مكان الكرة منك"), en=("The ball was beside you", "The ball was above your head instead of beside you", "Where the ball was from you")),
    "low_elbow": dict(ar=("كوعك كان بمستوى كتفك أو أعلى وقت الضربة", "كوعك كان تحت كتفك وقت الضربة", "ارتفاع كوعك"), en=("Your elbow was level with your shoulder or higher at contact", "Your elbow was below your shoulder at contact", "Elbow height")),
    "moving_back": dict(ar=("ما كنت ترجع لورا وقت الضربة", "كنت ترجع لورا وقت الضربة", "حركتك وقت الضربة"),
                        en=("You were not moving backwards at contact", "You were still moving backwards at contact", "Movement at contact")),
    "low_contact": dict(ar=("ضربتها ويدك فوق راسك", "ضربتها ويدك مو فوق راسك", "ارتفاع يدك وقت الضربة"),
                        en=("Your hand was above your head at contact", "Your hand was not above your head at contact", "Hand height at contact")),
    "hand_low_ready": dict(ar=("يدك كانت مرفوعة وجاهزة قبل الكرة", "يدك كانت تحت خصرك قبل ما تجيك الكرة", "جاهزية يدك"),
                           en=("Your hand was up and ready before the ball came", "Your hand was below your waist before the ball came", "Hand readiness")),
    "high_backswing": dict(ar=("سحبتك قبل الفولي ما ارتفعت", "يدك ارتفعت فوق كتفك قبل فولي منخفض", "السحبة قبل الضربة"),
                           en=("Your take-back stayed low", "Your hand went above your shoulder before a lower volley", "Take-back")),
    "no_recovery": dict(ar=("تقدمت للشبكة بعد الضربة", "ما تقدمت للشبكة بعد الضربة", "الرجوع للشبكة"),
                        en=("You moved back toward the net after the shot", "You did not move back toward the net after the shot", "Recovery to the net")),
}
FACT = {"still_moving": dict(ar="جسمك كان للحين يتحرك قبل الضربة بأقل من ربع ثانية", en="your body was still moving less than a quarter of a second before contact")}
AREA = {"technique": dict(ar="تنفيذ الضربة", en="Technique"), "position": dict(ar="التوازن والرجوع", en="Balance and recovery"), "decision": dict(ar="اختيار الضربة", en="Shot choice")}
AREA_V = {"depends": dict(ar="على الحد بين خيارين", en="On the line between two options"), "risky": dict(ar="فيه خيار أهدى منها", en="There was a calmer option"), "fits": dict(ar="مناسبة لمكانك وتوازنك", en="It suited your place and balance"), "issue": dict(ar="فيها شيء تصلحه", en="Something to fix"), "clean": dict(ar="ما مسكنا غلط في اللي شفناه", en="No mistake caught in what we could see"), "unknown": dict(ar="ما نقدر نحكم", en="We cannot judge")}
WHY = {
    "type": dict(ar="ما تأكدنا من نوع الضربة", en="we were not sure of the shot type"),
    "ball": dict(ar="الكرة ما بانت بوضوح", en="the ball was not clear"),      # ليش ما قدرنا نحكم
    "hidden": dict(ar="المفاصل ما كانت باينة", en="the joints were not visible"), "far": dict(ar="أنت بعيد وصغير في الصورة", en="you are far away and small in the picture"),
    "close": dict(ar="قريب من الحد، وما نبي نخمن", en="it was too close to call"), "camera": dict(ar="الكاميرا تتحرك", en="the camera moves"),
    "high_view": dict(ar="الكاميرا عالية، فالارتفاع ما يبان صح", en="the camera is high up, so height does not show correctly"),
    "view": dict(ar="زاوية التصوير ما تبينه", en="this camera angle does not show it"), "short": dict(ar="المقطع انتهى قبل ما نشوف", en="the clip ended too early"),
    "ref": dict(ar="ما شفناك مواجه للكاميرا عشان نقارن", en="we never saw you face the camera to compare"), "high_ball": dict(ar="الكرة كانت عالية، فرفع اليد طبيعي", en="the ball was high, so a high hand is normal"),
}
HOW = {"ball": dict(ar="من تغير مسار الكرة", en="from the change in the ball's path"), "you": dict(ar="أنت حددتها", en="you set it"), "sound": dict(ar="من حركة يدك وصوت الضربة", en="from your hand speed and the sound"), "motion": dict(ar="من حركة يدك بس، تقديرية", en="from hand speed only, an estimate"), "guess": dict(ar="تقديرية", en="an estimate")}
SURE = {"high": dict(ar="تكررت، فنثق فيها", en="Repeated, so we trust it"), "medium": dict(ar="ثقة متوسطة", en="Medium confidence"), "low": dict(ar="ملاحظة أولية، صوّر ضربات أكثر عشان نتأكد", en="Early sign, film more shots to be sure")}
MEASURE = {
    "contact_h": dict(ar=("ارتفاع يدك وقت الضربة", "× طولك"), en=("Hand height at contact", "× your height")), "elbow_deg": dict(ar=("زاوية كوعك وقت الضربة", "°"), en=("Elbow angle at contact", "°")),
    "knee_deg": dict(ar=("أقل زاوية لركبتك قبل الضربة", "°"), en=("Smallest knee angle before the shot", "°")), "hand_up_s": dict(ar=("كم قبل الضربة رفعت يدك", "ث"), en=("How early your hand went up", "s")),
    "lean_deg": dict(ar=("ميلان جذعك وقت الضربة", "°"), en=("Trunk lean at contact", "°")), "speed": dict(ar=("أعلى سرعة ليدك", "طول/ث"), en=("Top hand speed", "heights/s")),
}


def sign(e: dict) -> dict:
    """جملة الدليل، حسب وش يقول."""
    x = SIGN[e["key"]]
    return x if "ar" in x else x[e["says"]]


def say(d: dict, lang: str) -> str:
    return d.get(lang) or d["ar"]

# وش كان المفروض تلعب؟
PLAY = {"bandeja": dict(ar="بانديخا عميقة", en="Deep bandeja"), "slow": dict(ar="بانديخا هادية وعميقة", en="Slow, deep bandeja"), "safe": dict(ar="بانديخا عميقة", en="Deep bandeja"), "behind": dict(ar="بانديخا إذا صرت ورا الكورة", en="Bandeja if you are behind the ball"),
        "smash": dict(ar="سماش على هدف", en="Smash to a target"), "placed": dict(ar="سماش من بعيد", en="Smash from far"), "glass": dict(ar="خلها للزجاج", en="Leave it for the glass"), "pass": dict(ar="خلها للزجاج", en="Leave it for the glass"), "leave": dict(ar="خلها للزجاج", en="Leave it for the glass")}
VERDICT = {"depends": dict(ar="مكانك على الحد بين خيارين، وعمق اللوب يحسم", en="You were on the line between two options, and the depth of the lob decides"), "same": dict(ar="اختيارك مناسب لهالموقف", en="Your choice fits this situation"), "other": dict(ar="اختيارك ممكن، وفيه أفضل منه غالبًا", en="Your choice can work, but another is usually better"), "risky": dict(ar="اختيارك أخطر من اللازم هنا", en="Your choice was riskier than it needed to be")}
CHANGES = {"near": dict(ar="إذا اللوب أعمق واضطريت ترجع، البانديخا أأمن.", en="If the lob were deeper and you had to move back, a bandeja would be safer."), "mid": dict(ar="إذا اللوب قصير ونازل قدامك وأنت ثابت، السماش يصير خيار زين. وإذا أعمق، خلها للزجاج.", en="If the lob were short, in front of you, and you were set, a smash would be a good option. If deeper, leave it for the glass."),
           "back": dict(ar="إذا قدرت تصير ورا الكورة وأنت ثابت، البانديخا تنفع.", en="If you can get behind the ball and set, a bandeja works.")}
RIVALS = {"back": dict(ar="الخصمين ورا في ملعبهم", en="Both opponents were deep in their court"), "net": dict(ar="الخصمين عند الشبكة", en="Both opponents were at the net"), "split": dict(ar="واحد من الخصمين قدام والثاني ورا", en="One opponent was up and the other back"), "mid": dict(ar="الخصمين في نص ملعبهم", en="Both opponents were in the middle of their side")}
MISSING = {"lob": dict(ar="ارتفاع اللوب وعمقه", en="the height and depth of the lob"), "mate": dict(ar="مكان خويك", en="where your partner was"), "rivals": dict(ar="مكان الخصمين", en="where the opponents were"), "score": dict(ar="النتيجة", en="the score")}
NO_PLACE = {"court": dict(ar="خطوط الملعب ما بانت كاملة", en="the court lines were not all visible"), "camera": dict(ar="الكاميرا تتحرك", en="the camera moves"), "side": dict(ar="التصوير من الجنب", en="the clip is filmed from the side"), "feet": dict(ar="رجولك ما بانت", en="your feet were not visible"), "kind": dict(ar="للحين نحكم على اختيار الضربات العالية بس", en="for now we judge the choice of overheads only")}


# بعد الضربة وين تروح
AFTER = {"bandeja": dict(ar="وبعدها ارجع للشبكة مع خويك.", en="Then go back to the net with your partner."), "smash": dict(ar="وبعدها خلك جاهز، ممكن ترجع لك الكورة.", en="Then stay ready, the ball may come back."), "glass": dict(ar="ارجع وعط نفسك مساحة عن الزجاج، والعب الكورة بعده.", en="Move back, leave yourself space from the glass, and play the ball after it.")}


def metres(d: float, lang: str) -> str:
    """تقريبي، لأقرب نص متر."""
    n, half = int(d), d % 1 >= 0.5
    if lang == "en":
        return f"about {d:g} m"
    w = ("نص متر", "متر", "مترين", "ثلاثة أمتار", "أربعة أمتار", "خمسة أمتار", "ستة أمتار", "سبعة أمتار", "ثمانية أمتار", "تسعة أمتار", "عشرة أمتار")[min(n, 10)]      # كتابة: خط الفيديو العربي ما فيه أرقام
    return "تقريبًا " + (w + " ونص" if half and n else w)


def situation(c: dict, lang: str) -> str:
    """وين كنت وكيف كنت، من القياس."""
    from .tactics import rivals_are

    r = rivals_are(c["rivals"])
    if lang == "en":
        return f"You were {metres(c['dist'], lang)} from the net and {'not moving back' if c['steady'] else 'still moving back'}." + (f" {RIVALS[r][lang]}." if r else "")
    return f"كنت على بعد {metres(c['dist'], lang)} من الشبكة، و{'ما كنت ترجع لورا' if c['steady'] else 'كنت للحين ترجع لورا'}." + (f" {RIVALS[r][lang]}." if r else "")
