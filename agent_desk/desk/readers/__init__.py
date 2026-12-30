"""القراء: استدعاء معزول للنموذج، بلا أي أداة، والنص يدخل كبيانات فقط.

كل قراءة عملية منفصلة تعمل من مجلد فارغ، فلا ترى ملفات ولا أسعاراً ولا موصلات ولا قراءات أخرى.
"""
import concurrent.futures as cf
import json
import math
import os
import pathlib
import re
import subprocess
import tempfile

from ..core import ROOT, DeskError, cfg, sha

CHOICES = ("BTC", "SPUS", "GLD", "CASH")
PROMPTS = pathlib.Path(__file__).parent / "prompts"


def prompt(kind):
    return (PROMPTS / f"{kind}.md").read_text(encoding="utf-8")


def version(kind, source):
    """نسخة القارئ: القالب والإعدادات ومصدر النص. تغيّر أي منها يعني قارئاً جديداً بعدّاد جديد."""
    return sha(prompt(kind) + (ROOT / "config/readers.toml").read_text(encoding="utf-8") + source)[:12]


def call_model(system, text, tier, effort=None, spent=None):
    """يعيد (نص الرد، ختم النموذج المستخدم). spent: قائمة تُجمع فيها التكلفة بأسعار القائمة."""
    c = cfg("readers")["call"]
    cmd = ["claude", "-p", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
           "--effort", effort or c["effort"], "--output-format", "json", "--system-prompt", system]
    model = os.environ.get(f"DESK_TIER_{tier}")
    if model:
        cmd += ["--model", model]
    elif tier != "A":
        raise DeskError(f"الفئة {tier} غير مضبوطة")
    with tempfile.TemporaryDirectory() as empty:
        r = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=c["timeout_s"], cwd=empty)
    try:
        out = json.loads(r.stdout)
    except ValueError:
        raise DeskError(f"رد غير مفهوم من القارئ: {(r.stdout + r.stderr)[:160]}") from None
    if spent is not None:
        spent.append(float(out.get("total_cost_usd") or 0))
    if r.returncode or out.get("is_error"):
        raise DeskError(f"فشل القارئ: {str(out.get('result'))[:160]}")
    used = sorted(out.get("modelUsage", {}))
    if len(used) != 1:
        raise DeskError("أكثر من نموذج شارك في الرد")
    return out["result"], sha(used[0])[:12]


def parse(kind, text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise DeskError("لا JSON في الرد")
    x = json.loads(m[0])

    def num(v, lo, hi):
        v = float(v)
        if not math.isfinite(v) or not lo <= v <= hi:
            raise DeskError("قيمة خارج الحدود")
        return v

    why = str(x.get("reason", ""))[:160]
    if kind == "critic":
        p = num(x["p_fail"], 0, 1)
        return {"p_fail": p, "veto": p >= cfg("readers")["critic"]["veto_at"], "reason": why}
    if kind == "allocator":
        p = {c: num(x[c], 0, 1) for c in CHOICES}
        if abs(sum(p.values()) - 1) > 0.02:
            raise DeskError("مجموع الاحتمالات ليس 1")
        return {"p": {c: round(v / sum(p.values()), 6) for c, v in p.items()}, "reason": why}
    if kind == "manager":
        return {"positions": [{"symbol": str(p["symbol"]).upper(), "weight": num(p["weight"], 0, 1), "score": num(p["expected_excess_pct"], -100, 100),
                               "confidence": num(p["confidence"], 0, 1), "reason": str(p.get("reason", ""))[:160]} for p in x["positions"]]}
    d, c, q = num(x["direction"], -2, 2), num(x["confidence"], 0, 1), num(x["priced_in"], 0, 1)
    return {"direction": d, "confidence": c, "priced_in": q, "surprise": num(x["surprise"], 0, 1), "score": round(d * c * (1 - q), 4), "reason": why}


def read(kind, packets, tier="A", call=None, late=lambda: False):
    """يقرأ كل الحزم بالتوازي. الفاشل، ومن لم يصله الدور قبل المهلة، يُسجَّل فاشلاً ولا يُخمَّن."""
    call, c, system = call or call_model, cfg("readers")["call"], prompt(kind)

    def one(p):
        err = ""
        for _ in range(c["tries"]):
            if late():
                err = err or "انتهت مهلة القراءة"
                break
            try:
                text, model = call(system, p["text"], tier)
                return {"symbol": p["symbol"], "tier": tier, "model": model, "packet": sha(p["text"])[:16], **parse(kind, text)}
            except (DeskError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
                err = f"{type(e).__name__}: {e}"[:160]
        return {"symbol": p["symbol"], "tier": tier, "failed": err}

    with cf.ThreadPoolExecutor(c["workers"]) as ex:
        rows = list(ex.map(one, packets))
    return [r for r in rows if "failed" not in r], [r for r in rows if "failed" in r]
