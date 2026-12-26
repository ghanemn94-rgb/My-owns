"""يسمع كلام الكوتش ويقيس وضوحه، عشان نختار أوضح تسجيل لكل جملة. يشتغل داخل بيئة الاستوديو.

النموذج wav2vec2-large-xlsr-53-arabic (رخصة Apache-2.0). ما نطلب منه يكتب الكلام، نسأله كم الصوت مطابق للنص اللي عندنا.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import torch
from scipy.signal import resample_poly
from transformers import Wav2Vec2ForCTC
from transformers.utils import logging

logging.set_verbosity_error()
logging.disable_progress_bar()
GET = [("jonatasgrosman/wav2vec2-large-xlsr-53-arabic", "af46c2d8531b8dcbb5e23b952f739b372c2e5d2d", n) for n in ("config.json", "vocab.json", "pytorch_model.bin")]
# كل صوت والحروف اللي ممكن تنكتب له: القاف السعودية تنكتب غين أو كاف، والضاد والظاء واحد
SAME = {"ا": "اأإآء", "ض": "ضظ", "ق": "قغك", "ه": "هة", "ة": "ةهت", "و": "وؤ", "ي": "يىئ"} | {c: c for c in "|بتثجحخدذرزسشصطعغفكلمن"}
SOUNDS = list(SAME)
ONE = {"أ": "ا", "إ": "ا", "آ": "ا", "ء": "ا", "ظ": "ض", "ؤ": "و", "ى": "ي", "ئ": "ي", " ": "|"}


class Ear:
    def __init__(self, models: Path):
        v = json.loads((models / "vocab.json").read_text(encoding="utf-8"))
        self.net = Wav2Vec2ForCTC.from_pretrained(models, dtype=torch.float32).eval()
        used = set("".join(SAME.values()))
        self.quiet = [0] + [i for c, i in v.items() if len(c) == 1 and c not in used]        # السكوت والتشكيل
        self.cols = [[v[c] for c in s] for s in SAME.values()]

    @torch.inference_mode()
    def miss(self, text: str, x: np.ndarray, rate: int) -> float:
        """كم الصوت بعيد عن النص، لكل حرف. تحت 1 واضح، وفوق 1.6 غالبًا فيه كلمة غلط."""
        x = np.pad(resample_poly(x, 16000 // 1000, rate // 1000), 3200)
        with torch.autocast("cpu", torch.bfloat16, enabled=torch.cpu._is_amx_tile_supported()):
            y = self.net(torch.tensor((x - x.mean()) / (x.std() + 1e-7), dtype=torch.float32)[None]).logits
        y = torch.log_softmax(y.float(), -1)[0]
        y = torch.stack([torch.logsumexp(y[:, c], 1) for c in [self.quiet] + self.cols], 1)
        t = " ".join(re.sub(r"[^\u0621-\u064a ]", " ", re.sub(r"[\u064b-\u0652\u0640]", "", text)).split())
        k = torch.tensor([1 + SOUNDS.index(ONE.get(c, c)) for c in t])
        n = torch.nn.functional.ctc_loss(y[:, None], k[None], torch.tensor([len(y)]), torch.tensor([len(k)]), reduction="sum", zero_infinity=True).item()
        return (n + y.max(1).values.sum().item()) / len(k) if n else 99.0
