"""جمل تقرير المقطع بالعربي والإنجليزي. كلام التدريب نفسه من padel/knowledge."""

from __future__ import annotations

SHOT = {"smash": dict(ar="السماش", en="Smash"), "bandeja": dict(ar="البانديخا", en="Bandeja"), "volley": dict(ar="الفولي", en="Volley")}
MAYBE = {"smash": dict(ar="غالبًا سماش", en="Probably a smash"), "bandeja": dict(ar="غالبًا بانديخا", en="Probably a bandeja"), "volley": dict(ar="غالبًا فولي", en="Probably a volley")}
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


def say(d: dict, lang: str) -> str:
    return d.get(lang) or d["ar"]
