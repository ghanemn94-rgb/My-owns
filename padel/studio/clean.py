"""ينظف تسجيل الجوال قبل ما نتعلم منه الصوت: يشيل ضجة المكان وصداه، ويرجع وضوح الكلام. يشتغل داخل بيئة الاستوديو.

النموذج Resemble Enhance (رخصة MIT). بدونه النموذج اللي يتكلم يقلد الضجة مع الصوت، ويطلع الكلام كأنه رسالة صوتية.
"""

from __future__ import annotations

import sys
import types
from importlib.machinery import ModuleSpec
from pathlib import Path

import numpy as np
import torch

REPO = ("ResembleAI/resemble-enhance", "4e3510ce4a8391159f665903544c5150bee7b2cb")
GET = [(*REPO, "enhancer_stage2/ds/G/default/mp_rank_00_model_states.pt")]
STEPS, DEEP = 64, 0.9       # خطوات التنظيف، وكم يشيل من الضجة


class _None(types.ModuleType):
    """مكتبات التدريب والرسم اللي يستوردها وما نحتاجها."""
    __path__: list = []

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return type(k, (), {})


for n in ("deepspeed", "deepspeed.accelerator", "deepspeed.runtime", "deepspeed.runtime.engine", "deepspeed.runtime.utils", "ptflops", "celluloid", "resampy", "tabulate", "pandas", "matplotlib",
          "matplotlib.pyplot", "omegaconf", "rich", "rich.console", "rich.logging", "rich.panel", "rich.table"):
    if n not in sys.modules:
        sys.modules[n] = _None(n)
        sys.modules[n].__spec__ = ModuleSpec(n, None)       # بايثون 3.11 يطلبها لما أحد يسأل عن المكتبة
import resemble_enhance.utils.distributed                                  # noqa: E402,F401
from resemble_enhance.enhancer.enhancer import Enhancer                     # noqa: E402
from resemble_enhance.enhancer.hparams import HParams                       # noqa: E402
from resemble_enhance.inference import inference                            # noqa: E402


@torch.inference_mode()
def clean(models: Path, x: np.ndarray, rate: int, threads: int = 4) -> tuple[np.ndarray, int]:
    """الصوت النظيف، وتردده. نفس التسجيل يطلع نفس النتيجة كل مرة."""
    torch.set_num_threads(threads)
    Enhancer.summarize = lambda self: ""
    net = Enhancer(HParams(lcfm_training_mode="cfm", lcfm_z_scale=6, gan_training_start_step=None))
    net.load_state_dict(torch.load(models / GET[0][2], map_location="cpu", weights_only=True)["module"])
    net.eval()
    torch.manual_seed(1)
    net.configurate_(nfe=STEPS, solver="midpoint", lambd=DEEP, tau=0.5)
    y, r = inference(net, torch.from_numpy(np.array(x, np.float32)), rate, "cpu")
    return y.numpy(), int(r)
