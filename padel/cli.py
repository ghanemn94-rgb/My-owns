"""أوامر التشغيل: padel serve و padel studio و padel export و padel evaluate"""

from __future__ import annotations

import argparse
import subprocess
import warnings
from pathlib import Path


def serve(x: argparse.Namespace) -> None:
    import uvicorn

    from web.app import create_app, safe_host

    safe_host(x.host)
    if x.accounts:
        from . import config
        config.ACCOUNTS = True
    from .coach import claude, key
    if not claude.available():
        claude.KEY = key.load()
    print("الكوتش الذكي: " + ("له مفتاح." if claude.available() else "بدون مفتاح. شغّل padel key وحطه."))
    print(f"التطبيق شغال على http://{x.host}:{x.port}")
    uvicorn.run(create_app(), host=x.host, port=x.port, log_level="warning")


def ai_key(x: argparse.Namespace) -> None:
    """يحفظ مفتاح Claude في Keychain ويجربه بسؤال صغير."""
    import getpass

    from .coach import claude, key

    if not key.mac():
        raise SystemExit("هذا الأمر للماك. على غيره حط المفتاح في ANTHROPIC_API_KEY.")
    if x.forget:
        print("انحذف المفتاح من هالجهاز." if key.forget() else "ما فيه مفتاح محفوظ.")
        return
    if not x.check:
        try:
            if not key.save(getpass.getpass("الصق المفتاح واضغط Enter (ما راح يظهر شيء): ").strip()):
                raise SystemExit("ما انحفظ المفتاح في Keychain.")
        except ValueError as e:
            raise SystemExit(str(e))
        print("انحفظ في Keychain.")
    claude.KEY = key.load()
    if not claude.available():
        raise SystemExit("ما فيه مفتاح محفوظ. شغّل padel key")
    b = claude.Budget(0.05)
    try:
        claude.Claude(b).say("Reply with one short Arabic sentence.", [{"role": "user", "content": "قل: الكوتش جاهز"}], 2000, "low", 60)
    except claude.CoachError as e:
        raise SystemExit(f"المفتاح محفوظ بس ما اشتغل. {e}")
    print(f"جربناه واشتغل. كلفت التجربة {b.spent:.4f}$. الحين شغّل: padel serve")


def learn(x: argparse.Namespace) -> None:
    """وش تعلم التطبيق من التصحيحات. --now يجرب نسخة جديدة، و--undo يرجع للي قبلها."""
    from .db import DB
    from .learn import NEED_CLIPS, NEED_SHOTS, Learner

    one = Learner(DB())
    if x.undo:
        v = one.undo()
        print(f"رجعنا للنسخة {v}." if v else "رجعنا للقواعد بدون تعلم.")
        return
    r = one.step(force=True) if x.now else None
    n = one.confirmed()
    print(f"ضربات مؤكدة ممكن نتعلم منها: {len(n)} من {NEED_SHOTS}، من {len({e['clip'] for e in n})} مقطع من {NEED_CLIPS}. الشغالة: نسخة {one.current()[0]} (صفر = القواعد بس)")
    if r:
        print(f"التجربة على مقاطع مخبية: كان صح {r['before']}، وصار {r['after']}. تصلح {r['fixed']} وتخرب {r['broke']}. " + ("دخلت." if r["ok"] else {"few": "العدد قليل، فما دخلت.", "worse": "خربت نوع كان ينعرف، فما دخلت.", "same": "ما تحسنت بما يكفي، فما دخلت."}[r["why"]]))


def account(x: argparse.Namespace) -> None:
    """بيانات النسخة الشخصية لحساب، أو كلمة سر جديدة لواحد نسيها."""
    import getpass

    from web import auth

    from . import config
    from .db import DB

    db = DB()
    u = db.user(email=auth.clean_email(x.email) or "-")
    if not u:
        raise SystemExit("ما فيه حساب بهالبريد. سجّل من التطبيق أول.")
    if x.do == "claim":
        try:
            print(f"انتقل {db.claim(config.DEFAULT_OWNER, u['id'])} لاعب وكل فيديوهاتهم للحساب.")
        except ValueError as e:
            raise SystemExit(str(e))
        return
    if x.do == "link":
        if not config.URL:
            print("اكتب رابط التطبيق في PADEL_URL عشان يطلع الرابط كامل.")
        print(f"رابط ينفع مرة وحدة خلال يوم. أرسله لصاحب الحساب بس:\n{auth.reset_link(db, u['id'], 86400)}")
        return
    p = getpass.getpass("كلمة السر الجديدة: ")
    if len(p) < auth.MIN_PASS:
        raise SystemExit("كلمة السر لازم تكون 10 خانات أو أكثر.")
    db.update_user(u["id"], pass_hash=auth.hash_pass(p))
    db.end_sessions(u["id"])
    print("تغيرت، وطلع من كل الأجهزة.")


def backup(x: argparse.Namespace) -> None:
    from . import care
    from .db import DB

    try:
        print(f"انحفظت النسخة وتأكدنا منها: {care.backup(DB(), x.folder, x.videos, x.keep)}")
    except (ValueError, OSError) as e:
        raise SystemExit(f"ما انحفظت النسخة. {e}")


def restore(x: argparse.Namespace) -> None:
    from . import care

    try:
        n = care.restore(x.copy, x.folder)
    except (ValueError, OSError) as e:
        raise SystemExit(f"ما رجعت النسخة. {e}")
    print(f"رجعت: {n['player']} لاعب و{n['match']} فيديو. شغّل التطبيق عليها بـ PADEL_DATA_DIR={x.folder}")


def usage(x: argparse.Namespace) -> None:
    """كم كلف التشغيل: عدد، ونجاح، ورموز، ودولار، وثواني معالجة."""
    import time

    from .db import DB

    rows = DB().usage(time.time() - x.days * 86400)
    for r in rows:
        print(f"{r['kind']}: {r['n']} (نجح {r['ok']})، {r['usd']:.4f}$ = {r['usd'] * 3.75:.2f} ريال، رموز {r['tokens_in']}+{r['tokens_out']}، معالجة {r['seconds']:.0f} ث، للواحد {r['usd'] / r['n']:.4f}$ و{r['seconds'] / r['n']:.0f} ث")
    if not rows:
        print("ما فيه استخدام مسجل.")


def evaluate(x: argparse.Namespace) -> None:
    from . import config, pipeline
    from . import evaluate as E
    from .db import DB
    from .storage import MatchFiles

    db = DB()
    m = db.match(config.DEFAULT_OWNER, x.match)
    if not m or not m["setup"]:
        raise SystemExit("المباراة غير موجودة أو ما تحللت.")
    p = db.player(config.DEFAULT_OWNER, m["player_id"])["profile"]
    f, L = MatchFiles(config.DEFAULT_OWNER, x.match, db.path.parent), E.load_labels(x.labels)
    keep = f.path("analysis.json").read_bytes()
    try:
        cols = {"بدون ساعة": E.score(pipeline.analyze(f, p, m["context"], m["setup"]), L, f)}
        s = f.read_json("sensor_sync.json")
        if s:
            cols["مع الساعة"] = E.score(pipeline.analyze(f, p, m["context"], m["setup"], sensor=s), L, f)
    finally:
        f.path("analysis.json").write_bytes(keep)
    print(E.table(cols))


def export(x: argparse.Namespace) -> None:
    from . import config
    from .report.export import export as write
    from .storage import MatchFiles

    try:
        print(f"التقرير في {write(MatchFiles(config.DEFAULT_OWNER, x.match), x.folder, note=x.note)}")
    except ValueError as e:
        raise SystemExit(str(e))


def studio(a: argparse.Namespace) -> None:
    from . import studio as S

    if a.voice and not a.voice.is_file():
        raise SystemExit(f"ما لقينا الملف: {a.voice}")
    try:
        if not (a.voice and S.ready()):
            S.setup()
    except (S.StudioError, OSError, subprocess.CalledProcessError) as e:
        raise SystemExit(f"الاستوديو ما تجهز. شغل الأمر مرة ثانية ويكمل من وين وقف.\n{e}")
    if a.voice:
        try:
            S.learn(a.voice, a.text)
        except (S.StudioError, OSError) as e:
            raise SystemExit(f"صوتك ما انحفظ. {e}")
        print(f"انحفظ صوتك على جهازك بس: {S.mine()}\nتبي ترجع للصوت المصنوع؟ احذف هالملف.")
    print("جاهز. فيديو الكوتش الجاي " + ("بصوتك والوجه الحقيقي." if S.mine().exists() else "بالصوت الجديد والوجه الحقيقي."))


def main() -> None:
    a = argparse.ArgumentParser(prog="padel", description="محلل مباريات البادل")
    s = a.add_subparsers(dest="cmd", required=True)
    v = s.add_parser("serve", help="يشغل التطبيق")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8000)
    v.add_argument("--accounts", action="store_true", help="كل شخص بحسابه. رمز PADEL_PASSCODE يصير رمز الدعوة للتسجيل")
    v.set_defaults(fn=serve)
    k = s.add_parser("key", help="يحفظ مفتاح Claude في Keychain على الماك ويجربه")
    k.add_argument("--check", action="store_true", help="يجرب المحفوظ بدون ما يطلب مفتاح")
    k.add_argument("--forget", action="store_true", help="يحذفه من الجهاز")
    k.set_defaults(fn=ai_key)
    n = s.add_parser("learn", help="وش تعلم التطبيق من تصحيحات اللاعبين")
    n.add_argument("--now", action="store_true", help="يجرب نسخة جديدة الحين، وما يدخلها إلا إذا نجحت")
    n.add_argument("--undo", action="store_true", help="يرجع للنسخة اللي قبل")
    n.set_defaults(fn=learn)
    c = s.add_parser("account", help="claim: ينقل بياناتك الحالية لحسابك. password: كلمة سر جديدة. link: رابط يغير منه كلمة سره بنفسه")
    c.add_argument("do", choices=["claim", "password", "link"])
    c.add_argument("email")
    c.set_defaults(fn=account)
    b = s.add_parser("backup", help="نسخة احتياطية في مجلد برا بيانات التطبيق")
    b.add_argument("folder", type=Path)
    b.add_argument("--videos", action="store_true", help="مع الفيديوهات. بدونها النسخة أصغر بكثير، والتقارير كلها فيها")
    b.add_argument("--keep", type=int, default=14, help="كم نسخة تبقى، والأقدم تنحذف. صفر: ما ينحذف شيء")
    b.set_defaults(fn=backup)
    r = s.add_parser("restore", help="يرجع نسخة لمجلد فاضي. ما يكتب فوق شيء")
    r.add_argument("copy", type=Path)
    r.add_argument("folder", type=Path)
    r.set_defaults(fn=restore)
    g = s.add_parser("usage", help="تكلفة التشغيل الفعلية")
    g.add_argument("--days", type=int, default=30)
    g.set_defaults(fn=usage)
    e = s.add_parser("evaluate", help="يقيس الدقة على مقطع معلّم، بالساعة وبدونها")
    e.add_argument("match")
    e.add_argument("labels", type=Path)
    e.set_defaults(fn=evaluate)
    o = s.add_parser("export", help="يطلع التقرير كمجلد ينفتح بدون سيرفر")
    o.add_argument("match")
    o.add_argument("folder", type=Path)
    o.add_argument("--note", default="", help="سطر يطلع فوق التقرير")
    o.set_defaults(fn=export)
    t = s.add_parser("studio", help="يجهز صوت الكوتش ووجهه الحقيقي، مرة وحدة")
    t.add_argument("--voice", type=Path, help="تسجيل صوتك أنت (أو أحد وافق): صوت أو فيديو، 5 إلى 60 ثانية. ينحفظ على جهازك بس، والكوتش يتكلم به")
    t.add_argument("--text", default="", help="الكلام اللي في التسجيل كلمة كلمة. معه يطلع الشبه أقوى")
    t.set_defaults(fn=studio)
    x = a.parse_args()
    warnings.filterwarnings("ignore", "Mean of empty slice|All-NaN|Degrees of freedom")   # لاعب مو ظاهر في لقطات، والكود يتعامل معها
    x.fn(x)


if __name__ == "__main__":
    main()
