"""لغة الصفحة والتقرير. التقرير ينحفظ بالعربي، والإنجليزي يطلع وقت العرض من هنا: الجملة الثابتة من EN، والجملة اللي فيها رقم أو اسم من SHAPES.
كلام المحلل الذكي ما يترجم هنا: يبقى باللغة اللي انكتب فيها."""

from __future__ import annotations

import re
from contextvars import ContextVar

LANG: ContextVar[str] = ContextVar("lang", default="ar")

EN = {
    # التصوير
    "ممتاز": "Excellent", "جيد": "Good", "محدود": "Limited", "مقطع قصير": "Short clip",
    "كل شيء: التمركز، المسافات، الضربات، التكتيك، والمستوى.": "Everything: positioning, distances, shots and tactics.",
    "التكنيك والنقاط وتمركز تقريبي.": "Technique, points and approximate positioning.", "تكنيك ضرباتك وأخطاؤك.": "Your shot technique and errors.", "ملاحظات على التكنيك.": "Notes on technique.",
    "المسافات تقريبية، لأن الكاميرا مو خلف الملعب.": "Distances are approximate because the camera is not behind the court.",
    "التمركز والمسافات، لأن الكاميرا تتحرك أو الملعب مو كامل.": "Positioning and distances, because the camera moves or the court is cut off.",
    "المستوى وأرقام المباراة، لأن الوقت قصير.": "Match numbers, because the video is short.",
    "الإضاءة ضعيفة، فممكن نفوّت ضربات في الجهة البعيدة.": "The light is low, so we may miss shots on the far side.",
    "الصورة مو واضحة. نظف العدسة وثبت الفوكس المرة الجاية.": "The picture is not sharp. Clean the lens and lock the focus next time.",
    "الفيديو بالطول. صوّر بالعرض عشان يطلع الملعب كامل.": "The video is vertical. Film sideways so the whole court fits.",
    "عدد اللقطات قليل. صوّر على 30 أو 60 لقطة بالثانية.": "The frame rate is low. Film at 30 or 60 frames per second.",
    "ما فيه صوت، والصوت يساعدنا نحدد وقت كل ضربة.": "There is no sound, and sound helps us time each shot.",
    "ما تأكدنا من خطوط الملعب، فأرقام مكانك تقريبية.": "We could not confirm the court lines, so your position numbers are approximate.",
    "الكاميرا مو خلف الملعب، فأرقام مكانك تقريبية.": "The camera is not behind the court, so your position numbers are approximate.",
    "الكاميرا تحركت وقت التصوير، فأرقام مكانك تقريبية.": "The camera moved during filming, so your position numbers are approximate.",
    "كنت برا الصورة جزء من وقت اللعب، فأرقام مكانك تقريبية. ميّل الجوال للأرض أكثر المرة الجاية.": "You were out of the picture for part of the play, so your position numbers are approximate. Tilt the phone further down next time.",
    "ما تأكدنا أي واحد أنت في نقاط كثيرة، فأرقامك تقريبية.": "We were not sure which player is you in many points, so your numbers are approximate.",
    "عدد الضربات طلع أكثر من المعقول. ممكن فيه شبك قدام الكاميرا أو ملاعب جنبكم، فأرقامك تقريبية. خل قدام الجوال زجاج مو شبك.": "We counted more shots than is likely. There may be a fence in front of the camera or courts beside you, so your numbers are approximate. Film through glass, not fence.",
    "ما قدرنا نقيس مكانك في الجهتين، لأن الأماكن طلعت برا الملعب. غالبًا الكاميرا منخفضة. ارفع الجوال المرة الجاية.": "We could not measure your position on either side, because the positions came out off the court. The camera is probably low. Put the phone higher next time.",
    "ما قدرنا نقيس مكانك وأنت في الجهة البعيدة، لأن الكاميرا منخفضة. أرقام مكانك من الجهة القريبة بس.": "We could not measure your position on the far side, because the camera is low. Your position numbers come from the near side only.",
    "ما قدرنا نقيس مكانك وأنت في الجهة القريبة. أرقام مكانك من الجهة البعيدة بس.": "We could not measure your position on the near side. Your position numbers come from the far side only.",
    "بعض الأرقام تقريبية لأن اللعب أو الضربات اللي شفناها قليلة.": "Some numbers are approximate because we saw little play or few shots.",
    # المراحل
    "نجهز الفيديو": "Preparing the video", "ننزّل الفيديو من Drive": "Downloading the video from Drive", "نسمع صوت الضربات": "Listening for shots", "نحدد وقت اللعب": "Finding the playing time", "نقص التوقفات": "Cutting the stops", "نتابع حركة اللاعبين": "Following the players",
    "نحدد الضربات والنقاط": "Finding the shots and points", "نعرف أي واحد أنت": "Working out which player is you", "المحلل يراجع نقاطك": "Reviewing your points", "نكتب التقرير": "Writing the report", "نجهز المقاطع": "Making the clips",
    # الأخطاء
    "ما قدرنا نحدد مكانك من الضغطة. اختر لقطة ثانية تكون فيها واضح واضغط على نفسك مرة ثانية.": "We could not place you from that tap. Choose another frame where you are clear and tap yourself again.",
    "الفيديو ما فيه لقطات مقروءة": "The video has no readable frames",
    "مساحة الجهاز ممتلئة. فضّ مساحة وجرب من جديد، والفيديو سليم.": "Storage is full. Free some space and try again. The video is fine.",
    "الرابط مو رابط ملف من Google Drive.": "That is not a link to a Google Drive file.", "الصق رابط ملف من Google Drive، والمشاركة على (أي شخص معه الرابط).": "Paste a Google Drive file link that is shared with (Anyone with the link).",
    "ما قدرنا نفتح الرابط. تأكد إن المشاركة على (أي شخص معه الرابط).": "We could not open the link. Check that it is shared with (Anyone with the link).",
    "الملف مو متاح. غيّر المشاركة في Drive إلى (أي شخص معه الرابط) وجرب مرة ثانية.": "The file is not available. Change sharing in Drive to (Anyone with the link) and try again.", "التنزيل انقطع. جرب مرة ثانية.": "The download stopped. Try again.",
    "نحتاج 4 نقاط على الأقل": "We need at least 4 points", "النقاط على خط واحد. اختر نقاط متباعدة": "The points are in one line. Spread them out", "النقاط ما تكوّن ملعب صحيح": "The points do not form a valid court",
    "مصدر الطلب غير مسموح": "Request not allowed", "هذا مقطع ضربة، مو مباراة": "This is a shot clip, not a match", "الرمز غلط": "Wrong passcode", "حجم غير متوقع": "Unexpected size", "المباراة تحت التحليل": "The match is being analysed", "ما فيه لقطة في هذا الوقت": "There is no frame at that time",
    "لازم تأكد موافقة اللاعبين الباقين على التصوير والتحليل.": "Please confirm that the other players agree to being filmed and analysed.", "اللاعب أصغر من 13 سنة، فلازم موافقة ولي أمره.": "This player is under 13, so a guardian must agree.",
    "قارن الخطوط بخطوط الملعب، وعلّم إنك تأكدت.": "Compare the lines with the court lines, then tick that you checked.",
    "الخطوط ما طابقت خطوط الملعب في الصورة. تأكد إن الخط البعيد على الأرض ورا الشبكة، مو على الشريط الأبيض فوقها. عدّل النقاط، أو كمّل ونكتب أرقام التمركز تقريبية.": "The lines did not match the court in the picture. Check that the far line is on the ground behind the net, not on the white tape. Move the points, or continue and we mark position numbers as approximate.",
    "ما نقدر نعيد الحين": "We cannot run it again right now", "ارفع الفيديو من جديد": "Upload the video again", "ما فيه فيديو": "There is no video", "المقطع غير موجود": "Clip not found", "فيديو الكوتش مو جاهز": "The coach video is not ready",
    "محادثة الكوتش تحتاج مفتاح Claude.": "The coach chat needs a Claude key.", "سؤالك طويل. اختصره شوي.": "Your question is long. Shorten it a little.", "خلصت أسئلة هذي المباراة. ارفع مباراة جديدة ونكمل.": "You have used the questions for this match. Upload a new match to continue.", "المحادثة مو مرتبة.": "The chat is out of order.",
    "تصحيح غير صالح": "Invalid correction", "لغة غير معروفة": "Unknown language", "ما لقينا متصفح يطلع PDF على هذا الجهاز. افتح التقرير واطبعه من المتصفح.": "This server cannot make a PDF. Open the report and print it from your browser.",
    "ما كنت باين في هالضربة": "You were not visible in this shot", "ما قدرنا نقرأ مقطعك": "We could not read your clip", "ما قدرنا نجهز نسخة المشاركة": "We could not make the copy to share", "ما قدرنا نجهز مقطعك": "We could not make your clip",
    "البيانات": "Details",
    # الملعب
    "الزاوية البعيدة يسار": "Far left corner", "الزاوية البعيدة يمين": "Far right corner", "الزاوية القريبة يمين": "Near right corner", "الزاوية القريبة يسار": "Near left corner", "أسفل الشبكة يسار": "Bottom of the net, left", "أسفل الشبكة يمين": "Bottom of the net, right",
    "خط الإرسال البعيد يسار": "Far service line, left", "خط الإرسال البعيد بالنص": "Far service line, middle", "خط الإرسال البعيد يمين": "Far service line, right", "خط الإرسال القريب يسار": "Near service line, left", "خط الإرسال القريب بالنص": "Near service line, middle", "خط الإرسال القريب يمين": "Near service line, right",
    # الساعة
    "ما عرفنا نوع الملف. صدّر CSV من SensorLog وفيه Device Motion (التسارع والدوران).": "We do not know this file. Export a CSV from SensorLog with Device Motion (acceleration and rotation).",
    "الساعة كانت على اليد الثانية، فما تحس بالضربات. البسها على يد المضرب المرة الجاية.": "The watch was on the other hand, so it cannot feel your shots. Wear it on the racket hand next time.",
    "ارفع الفيديو أول.": "Upload the video first.", "الفيديو بدون صوت، فما نقدر نزامن الساعة معه.": "The video has no sound, so we cannot sync the watch with it.", "الملف ما فيه عمود وقت.": "The file has no time column.", "التسجيل قصير. نحتاج دقيقة على الأقل.": "The recording is short. We need at least a minute.",
    "ما لقينا قراءات حركة كافية في الملف. تأكد إن Device Motion مفعّل.": "There is not enough motion data in the file. Check that Device Motion is on.",
    "ما لقينا الخمس تصفيقات في الصوت أو في الساعة، وعدد الضربات قليل للمطابقة.": "We did not find the five claps in the sound or the watch, and there are too few shots to match.",
    "ما قدرنا نطابق الساعة مع الفيديو. تأكد إن الملف لنفس المباراة، وصفّق 5 مرات قدام الكاميرا المرة الجاية.": "We could not match the watch with the video. Check that the file is from this match, and clap 5 times in front of the camera next time.",
    # أسئلة المباراة
    "نوع المباراة": "Match type", "ودية": "Friendly", "تنافسية": "Competitive", "تمرين": "Training", "النتيجة (اختياري)": "Score (optional)", "وين لعبت في هذي المباراة؟": "Which side did you play in this match?",
    "كنت لابس ساعة؟": "Did you wear a watch?", "أبل": "Apple", "سامسونج أو Wear OS": "Samsung or Wear OS", "غيرها": "Other", "على أي يد كانت الساعة؟": "Which hand was the watch on?", "يد المضرب": "Racket hand", "اليد الثانية": "Other hand",
    # القياسات
    "وقتك عند الشبكة": "Time at the net", "نسبة وقت اللعب وأنت أقرب من 4 متر للشبكة": "Share of play when you were closer than 4 m to the net", "وقتك بنص الملعب": "Time in mid-court", "بين 4 و7 متر من الشبكة": "Between 4 and 7 m from the net", "وقتك في الخلف": "Time at the back", "أبعد من 7 متر عن الشبكة": "Further than 7 m from the net",
    "بُعدك المعتاد عن الشبكة": "Your usual distance from the net", "نص الوقت أقرب من هذا الرقم ونصه أبعد": "Closer than this half the time and further the other half", "المسافة بينك وبين شريكك": "Gap to your partner", "أغلب وقت اللعب": "For most of the play",
    "واحد قدام والثاني ورا": "One up, one back", "وقت ما بينكم أكثر من 2.5 متر قدام وورا": "Time with more than 2.5 m between you, front to back", "المسافة بالدقيقة وقت اللعب": "Distance per minute of play", "كم تتحرك فعليًا والكرة شغالة": "How much you move while the ball is in play",
    "سرعتك القصوى المعتادة": "Your usual top speed", "أسرع 5% من حركتك": "The fastest 5% of your movement", "ضرباتك في النقطة": "Your shots per point", "متوسط عدد ضرباتك في كل نقطة": "Average number of your shots in each point", "نصيبك من ضربات فريقك": "Your share of the team shots", "50% يعني متساوين": "50% means equal",
    "الضربات فوق الراس": "Overheads", "من مجموع ضرباتك بدون الإرسال": "Of all your shots except serves", "الفولي": "Volleys", "ضرباتك من عند الشبكة": "Shots from the net", "ضربات تلامس الكرة فيها أقرب من 4 متر": "Shots you hit from closer than 4 m",
    "طول النقطة المعتاد": "Usual point length", "من الإرسال لآخر ضربة": "From the serve to the last shot", "كم ترفع يدك في الضربة العالية": "How high your hand is on overheads", "لحظة ضرب الكرة": "At contact", "ارتفاع الكرة في الضربات الأرضية": "Contact height on groundstrokes", "لحظة ضربها، فورهاند وباكهاند": "At contact, forehand and backhand",
    "زاوية الركبة في الضربات الأرضية": "Knee angle on groundstrokes", "أصغر يعني ثنيت ركبتك أكثر. 180 يعني واقف": "Smaller means a deeper bend. 180 means standing straight", "سرعة يدك في الضربات الأرضية": "Hand speed on groundstrokes", "تقديرية من الصورة": "Estimated from the picture", "سرعة يدك فوق الراس": "Hand speed on overheads",
    "م": "m", "م/د": "m/min", "م/ث": "m/s", "ث": "s", "× طولك": "× your height", "طول/ث": "heights/s", "من وقت اللعب": "of playing time",
    "حضورك عند الشبكة قوي": "You are strong at the net", "قرّب للشبكة أكثر": "Get closer to the net", "ما تضيع بنص الملعب": "You do not get stuck in mid-court", "لا توقف بنص الملعب": "Do not stop in mid-court", "مسافتك مع شريكك مضبوطة": "Your gap to your partner is right", "افتح مسافة بينك وبين شريكك": "Open the gap to your partner", "قرّب من شريكك": "Get closer to your partner",
    "تتحركون سوا أنت وشريكك": "You and your partner move together", "تحركوا سوا قدام وورا": "Move up and back together", "تضرب من عند الشبكة كثير": "You hit a lot from the net", "اكسب كرات أكثر من عند الشبكة": "Win more balls at the net", "تنزل للكرة زين": "You get down to the ball well", "اثنِ ركبك أكثر": "Bend your knees more",
    # الضربات
    "مو ضربة": "Not a shot", "إحنا": "Us", "هم": "Them", "أنا": "Me", "شريكي": "My partner", "الخصم": "Opponent", "ضربة حاسمة": "Winner", "خطأ مباشر": "Unforced error", "خطأ من ضغط": "Forced error",
    "إرسال": "Serve", "رد إرسال": "Return", "فورهاند": "Forehand", "باكهاند": "Backhand", "فولي فورهاند": "Forehand volley", "فولي باكهاند": "Backhand volley", "ضربة فوق الراس": "Overhead", "بانديخا": "Bandeja", "فيبورا": "Vibora", "سماش": "Smash", "لوب": "Lob", "باخادا": "Bajada", "دفاع من الزجاج": "Glass defence", "دروب شوت": "Drop shot", "غير محدد": "Unknown",
    "الضربات الأرضية": "Groundstrokes", "الدفاع من الزجاج": "Glass defence", "اللوب": "Lob", "الإرسال": "Serve", "الثبات": "Consistency", "القرار": "Decisions", "الزجاج": "Glass", "الشبكة": "Net", "فوق الراس": "Overheads", "اليمين": "Right", "اليسار": "Left",
    "تجهيز متأخر للمضرب": "Late racket preparation", "تضرب الكرة متأخر (ورا جسمك)": "Late contact (behind your body)", "تضربها وهي نازلة": "Hitting it as it drops", "ركبك واقفة": "Straight knees", "تضرب وأنت مو متوازن": "Off balance at contact", "مكانك غلط قبل الضربة": "Wrong position before the shot", "اختيار ضربة غير مناسبة": "Wrong shot choice",
    "قوة زايدة": "Too much power", "رجولك تتأخر": "Late footwork", "قراءة ارتداد الزجاج": "Reading the glass rebound", "وجه المضرب أو المسكة": "Racket face or grip", "مو واضح": "Unclear", "فولي عميق": "Deep volley", "تصبر للزجاج": "Wait for the glass", "تهدّي الكرة": "Slow the ball down", "قطرية": "Cross-court", "على الخط": "Down the line", "تتقدم للشبكة": "Move up to the net", "تثبت ورا": "Stay back", "تخليها لشريكك": "Leave it to your partner",
    "نشوفها من أخطائك السهلة مقابل عدد ضرباتك.": "Judged from your easy errors against your number of shots.", "نشوفه من الضربات اللي كان لها حل أفضل.": "Judged from shots that had a better option.", "نشوفه من ضرباتك بعد الزجاج.": "Judged from your shots after the glass.", "نشوفها من الفولي.": "Judged from your volleys.", "نشوفها من ضرباتك فوق الراس.": "Judged from your overheads.", "نشوفه من اللوب.": "Judged from your lobs.",
    # المستوى
    "ما كتبت مستواك في Playtomic. تلقاه في ملفك عندهم، واكتبه في بياناتك هنا.": "You have not entered your Playtomic level. Find it in your profile there and add it to your details here.",
    # المقاطع والملاحظات
    "نقطة ممتازة": "Great point", "من أطول نقاطك": "One of your longest points", "المحلل الذكي مو مشغّل: ما حكمنا على جودة الضربات ولا من كسب كل نقطة.": "The AI reviewer is off: we did not judge shot quality or who won each point.",
    "دوران الكرة وسرعتها ونقطة ارتدادها: ما نقيسها من كاميرا وحدة.": "Ball spin, speed and bounce point: one camera cannot measure them.", "نوع الضربة وتوقيتها تقديرية لين نقيس دقتها على مباراة معلّمة يدويًا.": "Shot type and timing are estimates until we measure them on a match labelled by hand.",
    "وقفنا مراجعة النقاط عند سقف التكلفة، فبعض النقاط ما انراجعت.": "We stopped reviewing at the cost limit, so some points were not reviewed.", "شلنا من التقرير ملاحظات ما قدرنا نثبتها برقم أو مقطع.": "We removed notes that we could not back with a number or a clip.",
    "أرقام مباراتك": "Your match numbers", "هذا تقرير من القياسات. راجع الأولويات تحت، وكل وحدة معها مقطع.": "This report comes from measurements. See your priorities below, each with a clip.",
    "هذا تقرير من القياسات. ما عندنا أرقام مؤكدة تكفي نحكم على لعبك. شوف آخر الصفحة وش يحسّنها المباراة الجاية.": "This report comes from measurements. We do not have enough confirmed numbers to judge your play. See the end of the page for what would help next match.",
    "هذا تقرير من القياسات. ما طلعت فجوات واضحة عن المرجع.": "This report comes from measurements. We found no clear gap from the reference.",
    "وش أركز عليه في مباراتي الجاية؟": "What should I focus on in my next match?", "ليه خسرنا النقاط اللي راحت؟": "Why did we lose those points?", "عندي ربع ساعة، وش أتمرن؟": "I have 15 minutes. What should I practise?",
    # الخطة
    "إحماء 8 دقايق: مشي سريع، حركة كتف وورك، وتبادل كرات هادي.": "Warm up for 8 minutes: brisk walk, shoulder and hip movement, and easy rallying.", "نثبت الأساس": "Build the base", "نزيد التكرار": "Add repetitions", "نحطها تحت ضغط اللعب": "Put it under match pressure", "نخفف ونقيس": "Ease off and measure",
    "عندك ألم حاليًا. خلينا الخطة خفيفة، وراجع مختص قبل ما ترجع للضرب القوي أو الجري السريع.": "You are in pain now. We kept the plan light. See a professional before you go back to hard hitting or sprinting.",
    "حطينا 5 أيام كحد أعلى، والباقي راحة.": "We set 5 days at most and rest on the others.", "شلنا التمارين اللي تضغط على إصابتك. إذا طلع ألم، وقف وراجع مختص.": "We removed drills that load your injury. If you feel pain, stop and see a professional.", "بدلنا تمارين القفز والجري السريع بخيارات أخف على المفاصل.": "We swapped jumps and sprints for options that are easier on the joints.",
    # الشروحات
    "الفورهاند الصح": "the right forehand", "الباكهاند الصح": "the right backhand", "فولي الفورهاند في 3 دقايق": "the forehand volley in 3 minutes", "فولي الباكهاند الصح": "the right backhand volley", "البانديخا بالبطيء": "the bandeja in slow motion", "اللوب زي المصنف الأول": "the lob like the world number one", "كيف تلعبها من الزجاج": "how to play off the glass", "الإرسال في 90 ثانية": "the serve in 90 seconds", "متى تتقدم للشبكة": "when to move up to the net", "كيف تتحرك أسرع": "how to move faster",
    # الدراسات
    "طول النقطة يزيد مع المستوى: 7 إلى 9 ثواني للمبتدئين، و9 إلى 12 للاعبين على مستوى وطني. وضربات النقطة من 4 تقريبًا للمبتدئ إلى 6–9 للمستوى الأعلى.": "Points get longer with level: 7 to 9 seconds for beginners and 9 to 12 for national players. Shots per point go from about 4 for beginners to 6–9 at higher levels.",
    "في بطولات إيطالية تحت مستوى النخبة، 65% من النقاط انتهت بخطأ مباشر من الخصم.": "In Italian tournaments below elite level, 65% of points ended with an unforced error by the opponent.", "عند المحترفين، 40% من الأخطاء المباشرة تصير في أول 4 ثواني من النقطة.": "Among pros, 40% of unforced errors happen in the first 4 seconds of a point.",
    "عند الرجال المحترفين، فريق الإرسال حافظ على الشبكة في 65.9% من النقاط.": "Among male pros, the serving team kept the net in 65.9% of points.", "المحترفين يستخدمون البانديخا في 50 إلى 60% من النقاط، مرة أو مرتين في النقطة.": "Pros use the bandeja in 50 to 60% of points, once or twice a point.",
    "لاعب اليسار ضرباته القطرية والحاسمة أكثر من لاعب اليمين.": "Left-side players hit more cross-court shots and winners than right-side players.", "لاعب اليسار تسارعه وتوقفه بالساعة أكثر من لاعب اليمين.": "Left-side players accelerate and brake more per hour than right-side players.",
    "الهواة الرجال يكثرون من الفورهاند والسماش القوي، والمحترفين يكثرون من فولي الباكهاند والفيبورا والدروب شوت.": "Male amateurs hit more forehands and power smashes. Pros hit more backhand volleys, viboras and drop shots.",
    "نهائيان 2022 (رجال وسيدات)، 8 لاعبين، أول 11 دقيقة معلّمة من كل مباراة، وقت اللعب فقط.": "Two 2022 finals (men and women), 8 players, first 11 labelled minutes of each match, playing time only.",
}

DRILLS = {      # الاسم، الطريقة، الجرعة، علامة إنك ضبطتها. بالإنجليزي، والعربي في coach/drills.yaml
    "shadow_prep": ("Early preparation, no ball", "Stand ready. Each time your partner or phone says (right) or (left), turn your shoulders and raise the racket before your feet move.", "3 sets × 12 turns each side", "The racket is ready before the ball lands on your side"),
    "catch_front": ("Catch the ball in front", "Your partner throws balls by hand and you catch them with your racket hand in front of your front knee. Then do the same with the racket.", "3 sets × 10 balls", "You catch every ball in front of your body"),
    "low_split": ("Bend and hold", "Do a split step, then step to the ball with bent knees and hold for two seconds after the shadow shot.", "3 sets × 8 each side", "You can hold without leaning"),
    "chair_touch": ("Chair squats", "Lower slowly until you touch the chair and come back up with a straight back. If your knee hurts, go less deep or stop.", "3 sets × 10", "No pain, and knees over your toes"),
    "lob_deep": ("Deep lob to a target", "Your partner at the net feeds medium balls. Lift them over so they land between the service line and the glass.", "4 sets × 10 each side", "7 of 10 land past the service line"),
    "lob_pressure": ("Lob under pressure", "Two players at the net press you with volleys. No hard hitting: lob, or play a slow ball at the feet.", "5 rounds × 2 minutes", "You escape pressure with a lob, not a hard shot"),
    "glass_wait": ("Wait for the glass", "Your partner throws deep balls that hit the back glass. Move back with the ball, let it rebound, and hit it in front of you.", "4 sets × 10", "You hit after the rebound while moving forward"),
    "glass_double": ("Side and back glass", "Balls to the corner hit both walls. Turn with the ball, take small steps, and return it high and slow.", "4 sets × 8 each side", "6 of 8 go back over the net"),
    "volley_wall": ("Short volleys on a wall", "Stand two metres from a wall and volley softly, racket above the wrist and a short swing.", "4 sets × 40 seconds", "20 volleys in a row without stopping"),
    "volley_deep": ("Deep volley at the feet", "You are at the net and your partner is back. Volley past the service line, near the side glass, without power.", "4 sets × 12", "The ball bounces twice before it can come back hard"),
    "net_advance": ("Lob and move up together", "You and your partner start at the back. After the first good lob you both move up. The point counts only if both of you reach the net.", "12 points", "You reach the net together"),
    "no_mans_land": ("No standing in the middle", "Mark the area between the service line and the net zone. You may only pass through it. Whoever stops there after a shot loses the point.", "Points to 11", "After each shot you are either up or back"),
    "rope_partner": ("Rope with your partner", "Imagine a rope of 4 to 5 metres between you. A third person points right, left, forward and back, and you move together.", "4 rounds × 1 minute", "The gap stays steady and nobody goes first"),
    "call_mine": ("Call the ball", "Play points. For every ball in the middle, one of you must call (mine) or (yours) before it crosses the net.", "Points to 11", "No middle ball without a call"),
    "bandeja_slow": ("Calm bandeja", "Your partner feeds medium lobs. Prepare early, elbow high, hit at half power to the corner and go back to the net.", "4 sets × 8", "You are back in place before the opponent hits"),
    "overhead_foot": ("Overhead footwork", "From the net, move back with side steps, point at the ball with your other hand, and make a bandeja swing without a ball.", "3 sets × 8", "You get under the ball standing side-on"),
    "smash_choice": ("Smash or bandeja?", "Lobs of different depth. Short ones are a smash and deep ones a bandeja. Say your choice out loud before you hit.", "3 sets × 10", "You decide before the shot, and correctly"),
    "half_power": ("Points at half power", "Play full points. Any shot above half your power loses the point, except an easy ball at the net.", "Points to 11", "Fewer unforced errors"),
    "rally_20": ("20 balls without an error", "Rally cross-court softly from the back with your partner. Any error resets the count.", "Until you reach 20 three times", "Your count goes up each week"),
    "serve_target": ("Serve to a target and move up", "Serve softly to the corner near the glass and move straight up to the net.", "4 sets × 8", "7 of 8 in, with you at the net"),
    "return_low": ("Low return", "Return low at the server's feet or lob over them. No hard flat shots.", "3 sets × 10 each side", "You play 8 of 10 calmly in"),
    "ladder_feet": ("Quick short steps", "Ladder or lines: in and out, sideways, then a two-metre sprint to the side your partner calls.", "5 sets × 20 seconds, 40 rest", "Short steps and a still head"),
    "side_shuffle": ("Side shuffle between cones", "Two cones 4 metres apart. Shuffle and touch them calmly with bent knees.", "5 sets × 30 seconds, 30 rest", "Same speed in the last set"),
    "intervals": ("Padel intervals", "12 seconds of fast movement, then 20 seconds of walking, close to the rhythm of a point. Use a bike if your joints need a rest.", "15 rounds", "You finish without your speed collapsing"),
    "bike_intervals": ("Bike intervals", "12 seconds fast and 20 seconds easy on a stationary bike. Light load on the joints.", "15 rounds", "You get your breath back before the next round"),
    "core_antirot": ("Core stability", "Front plank, side plank, and holding your core steady against a band pulled from the side.", "3 rounds × 25 seconds each", "No back pain"),
    "cuff_band": ("Shoulder strength with a band", "Rotate the shoulder outwards with the elbow against your body, using a light band and slow movement. Stop if you feel pain.", "3 sets × 12 each arm", "You move without pain"),
    "calf_raise": ("Calf raises", "Raise your heels slowly and lower them slowly, then on one leg.", "3 sets × 12", "Lower slowly for three seconds"),
    "forearm_slow": ("Slow forearm strength", "Rest your forearm on a table, palm down, with a light weight. Lift your hand with help from the other and lower it slowly. Stop if you feel pain.", "3 sets × 12 each arm", "Lower slowly for three seconds, without pain"),
}
_DRILL = ("name", "how", "dose", "check")

SHAPES = [(re.compile(a, re.S), b) for a, b in (
    (r"كان الأفضل (.+)", "Better: {0}"), (r"(.+) تحتاج شغل", "{0}: needs work"), (r"أهم شيء تشتغل عليه: (.+)", "Your main thing to work on: {0}"), (r"اشرح لي أكثر: (.+)", "Tell me more: {0}"),
    (r"في كل مباراة ركز على شيء واحد: (.+)", "In every match focus on one thing: {0}"), (r"ابدأ بتمرين (.+)\.", "Start with this drill: {0}."),
    (r"(\d+) من (\d+) نقطة ما قدرنا نتأكد كيف انتهت\.", "We could not confirm how {0} of {1} points ended."), (r"(.+): ما شفنا ضربات كافية\.", "{0}: we did not see enough shots."),
    (r"(\d+) نقاط ما قدر المحلل يراجعها\.", "{0} points could not be reviewed."), (r"تكررت معك (\S+) مرات في النقاط اللي راجعناها\.", "It happened {0} times in the points we reviewed."),
    (r"متوسط الجودة (.+?)\.", "Average quality {0}."), (r"متوسط جودة (.+) ([\d.]+ من 5)\.", "Average quality, {0}: {1}."), (r"([\d.]+) من 5", "{0} out of 5"),
    (r"(.+)\. رقمك (.+?)، هدفك الجاي (.+?)، والمحترف في جهتك (.+)\.", "{0}. You: {1}. Your next goal: {2}. A pro on your side: {3}."), (r"(.+)\. رقمك (.+?) والمحترف في جهتك (.+)\.", "{0}. You: {1}. A pro on your side: {2}."),
    (r"تكررت (\d+) من (\d+) ضربة", "{0} of {1} shots"), (r"(\d+) من (\d+)", "{0} of {1}"), (r"(\S+) (م/د|م/ث|م|ث|× طولك|طول/ث)", "{0} {1}"),
    (r"المحلل الذكي ما اشتغل: (.+) هذا تقرير من القياسات فقط\. صلّح المشكلة وحدّث التقرير\.", "The AI reviewer did not run: {0} This report comes from measurements only. Fix the problem and update the report."),
    (r"النص الكامل ما انكتب: (.+) طلعنا لك تقرير من القياسات\.", "The full text was not written: {0} You have a report from the measurements."), (r"(.+) راجعنا (\d+) نقطة بس\.", "{0} We reviewed only {1} points."),
    (r"سرعة التسجيل (\d+) قراءة بالثانية، ونحتاج 50 على الأقل\. الأفضل 100\.", "The recording has {0} readings a second. We need at least 50, and 100 is better."),
    (r"راجع: (.+)", "Check: {0}"), (r"([^:]+): (.+)", "{0}: {1}"),
)]
_AR = re.compile(r"[ء-ي]")


def _drills_en() -> None:
    from .coach.plan import drills
    from .coach.write import _strip

    for k, d in drills().items():
        for f, en in zip(_DRILL, DRILLS.get(k, ())):
            EN.setdefault(d[f], en)
            EN.setdefault(d[f].rstrip("."), en.rstrip("."))
            EN.setdefault(d[f].rstrip(".") + ".", en.rstrip(".") + ".")
            if short := _strip(d[f]):       # تقرير القياسات يشيل من التمرين الجمل اللي فيها رقم
                EN.setdefault(short, _strip(en) or en)


def english(s: str) -> str | None:
    """الترجمة، أو None إذا ما نعرفها. ما نرجع جملة نصها عربي ونصها إنجليزي."""
    if not _AR.search(s):
        return s
    if not EN.get("_"):
        EN["_"] = "_"
        _drills_en()
    if s in EN:
        return EN[s]
    for rx, out in SHAPES:
        if m := rx.fullmatch(s):
            parts = [english(g) for g in m.groups()]
            if None not in parts:
                return out.format(*parts)
    return None


def t(ar: str, en: str | None = None) -> str:
    return ar if LANG.get() == "ar" else en if en is not None else english(ar) or ar


def both(d: dict) -> str:
    """نص المرجع {ar, en}."""
    return d.get(LANG.get()) or d["ar"]


def deep(x):
    """التقرير كله بلغة الصفحة، نسخة جديدة. القوائم والمفاتيح كما هي."""
    if LANG.get() == "ar":
        return x
    if isinstance(x, str):
        return t(x)
    if isinstance(x, list):
        return [deep(v) for v in x]
    if isinstance(x, dict):
        return {t(k) if isinstance(k, str) else k: deep(v) for k, v in x.items()}
    return x


_N = {"clip": ("مقطع واحد", "مقطعين", "مقاطع", "مقطع", "clip"), "shot": ("ضربة وحدة", "ضربتين", "ضربات", "ضربة", "shot"), "time": ("مرة", "مرتين", "مرات", "مرة", "time"), "note": ("ملاحظة", "ملاحظتين", "ملاحظات", "ملاحظة", "thing to work on"),
      "point": ("نقطة وحدة", "نقطتين", "نقاط", "نقطة", "point"), "match": ("مباراة وحدة", "مباراتين", "مباريات", "مباراة", "match"), "person": ("شخص واحد", "شخصين", "أشخاص", "شخص", "person")}
_S = {"match": "matches", "note": "things to work on", "person": "people"}


def num(n: int, of: str) -> str:
    """العدد مع اسمه: مقطع واحد، مقطعين، 5 مقاطع، 12 مقطع."""
    one, two, few, many, en = _N[of]
    if LANG.get() == "en":
        return f"{n} {en if n == 1 else _S.get(of, en + 's')}"
    return one if n == 1 else two if n == 2 else f"{n} {few if 3 <= n % 100 <= 10 else many}"
