"""صوت الكوتش السعودي. يشتغل داخل بيئة الاستوديو.

النموذج NAMAA-Saudi-TTS (رخصة MIT)، وهو Chatterbox (MIT) متدرب على اللهجة السعودية. يحط علامة مائية ما تنسمع توضح إن الصوت آلي، ونخليها.
صوت الكوتش نفسه في voices.npz: صوت مصنوع بالكامل، مو تقليد لشخص.

النموذج أحيانًا يغلط في كلمة. فكل جملة نسجلها كم مرة مع بعض، ونسمعها (hear.py)، وناخذ الأوضح.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from chatterbox import mtl_tts as M
from chatterbox.models.tokenizers import tokenizer
from safetensors.torch import load_file

from hear import Ear

HERE = Path(__file__).parent
RATE = 24000
FILES = ["t3_mtl23ls_v2.safetensors", "s3gen.safetensors", "grapheme_mtl_merged_expanded_v1.json"]
NAMAA, BASE = ("NAMAA-Space/NAMAA-Saudi-TTS", "d95c1ab6f4a48f1f8762876ef61c5da31bda23a1"), ("ResembleAI/chatterbox", "5bb1f6ee58e50c3b8d408bc82a6d3740c2db6e18")
GET = [(*NAMAA, FILES[0]), (*NAMAA, FILES[1]), (*BASE, FILES[2])]
LIFE, HOLD = 0.75, 0.3      # حماس الصوت، وكم يلتزم بالنص حرفيًا
TAKES, AGAIN = 4, 1.5       # كم تسجيل لكل جملة، ومتى نعيد الجملة
HEAT, REPEAT, MIN_P = 0.6, 2.0, 0.05     # حرارة أقل من الافتراضي: كلمات غلط أقل
GAP = 0.3                   # سكتة بين جملتين، ثواني

tokenizer.ChineseCangjieConverter = lambda *_: None        # للصيني بس، وينزّل ملف من النت كل مرة


def bits(text: str) -> list[str]:
    """النص جمل. الجملة القصيرة مرة تلتصق بجارتها، لأن النموذج يغلط في القصير."""
    out: list[str] = []
    for s in re.split(r"(?<=[.!؟])\s+", text.strip()):
        if out and min(len(out[-1]), len(s)) < 14:
            out[-1] += " " + s
        else:
            out.append(s)
    return out


class Voice:
    def __init__(self, models: Path, ear: Path, who: str, threads: int = 4):
        torch.set_num_threads(threads)
        amx = torch.cpu._is_amx_tile_supported()        # معالجات فيها AMX أسرع بنص الدقة، والصوت نفسه
        self.kind = torch.bfloat16 if amx else torch.float32
        t = M.T3(M.T3Config.multilingual())
        t.load_state_dict(load_file(models / FILES[0]), assign=True)        # بدون نسخة ثانية في الذاكرة
        t.eval().tfmr.to(self.kind)
        t.tfmr.config._attn_implementation = "sdpa"
        s = M.S3Gen()
        s.load_state_dict(load_file(models / FILES[1]), strict=False, assign=True)
        z = np.load(HERE / "voices.npz")
        g = lambda k: torch.from_numpy(z[f"{who}.{k}"])
        self.ref = dict(prompt_token=g("token").long(), prompt_token_len=torch.tensor([z[f"{who}.token"].shape[1]]), prompt_feat=g("feat").float(), prompt_feat_len=None, embedding=g("tone").float())
        self.cond = M.T3Cond(speaker_emb=g("who").float(), cond_prompt_speech_tokens=g("say").long(), emotion_adv=LIFE * torch.ones(1, 1, 1))
        self.t3, self.s3, self.words, self.ear = t, s.eval(), M.MTLTokenizer(str(models / FILES[2])), Ear(ear)
        self.mark = M.perth.PerthImplicitWatermarker()

    @torch.inference_mode()
    def _tokens(self, texts: list[str], seed: int, tick) -> list[torch.Tensor]:
        """رموز الصوت لكل النصوص مع بعض. نفس توليد Chatterbox، بس دفعة وحدة، واللي يخلص يطلع من الدفعة."""
        torch.manual_seed(seed)
        t3, h, E = self.t3, self.t3.hp, []
        at = t3.speech_pos_emb.get_fixed_embedding
        first = t3.speech_emb(torch.tensor([[h.start_speech_token]])) + at(0)
        for s in texts:
            k = self.words.text_to_tokens(M.punc_norm(s), language_id="ar").long()
            k = F.pad(F.pad(k, (1, 0), value=h.start_text_token), (0, 1), value=h.stop_text_token).repeat(2, 1)
            e, _ = t3.prepare_input_embeds(t3_cond=self.cond, text_tokens=k, speech_tokens=torch.full((2, 1), h.start_speech_token), cfg_weight=HOLD)
            E.append(torch.cat([e, first.expand(2, -1, -1)], 1))
        n, w = len(E), max(e.shape[1] for e in E)
        X = torch.cat([F.pad(e, (0, 0, w - e.shape[1], 0)) for e in E]).to(self.kind)
        A = torch.cat([F.pad(torch.ones(2, e.shape[1], dtype=torch.long), (w - e.shape[1], 0)) for e in E])
        P, past = (A.cumsum(1) - 1).clamp(min=0), None
        most = torch.tensor([4 * len(s) + 30 for s in texts])
        row, ids, out = torch.arange(n), torch.full((n, 1), h.start_speech_token), [None] * n
        for i in range(int(most.max()) + 1):
            o = t3.tfmr(inputs_embeds=X, attention_mask=A, position_ids=P, past_key_values=past, use_cache=True)
            past = o.past_key_values
            z = t3.speech_head(o.last_hidden_state[:, -1].float()).view(len(row), 2, -1)
            z = z[:, 0] + HOLD * (z[:, 0] - z[:, 1])
            s = z.gather(1, ids)
            z.scatter_(1, ids, torch.where(s < 0, s * REPEAT, s / REPEAT))
            p = torch.softmax(z / HEAT, -1)
            p[p < MIN_P * p.max(1, keepdim=True).values] = 0
            y = torch.multinomial(p, 1)
            ids = torch.cat([ids, y], 1)
            end = (y[:, 0] == h.stop_speech_token) | (i >= most[row])
            for q in end.nonzero()[:, 0].tolist():
                k = ids[q, 1:]
                out[row[q]] = k[k < 6561]
            tick((n - len(row) + int(end.sum())) / n)
            if end.all():
                break
            X = (t3.speech_emb(y) + at(i + 1)).repeat_interleave(2, 0).to(self.kind)
            A, P = F.pad(A, (0, 1), value=1), P[:, -1:] + 1
            if end.any():
                k = (~end).nonzero()[:, 0]
                k2 = torch.stack([2 * k, 2 * k + 1], 1).flatten()
                row, ids, X, A, P = row[k], ids[k], X[k2], A[k2], P[k2]
                past.batch_select_indices(k2)
        return out

    @torch.inference_mode()
    def _sound(self, k: torch.Tensor, steps: int) -> np.ndarray:
        with torch.autocast("cpu", torch.bfloat16, enabled=self.kind == torch.bfloat16):
            mel = self.s3.flow_inference(k, ref_dict=self.ref, n_cfm_timesteps=steps, finalize=True)
        x, _ = self.s3.hift_inference(mel.float())
        x = x.squeeze(0).numpy().astype(np.float32)
        x[: len(self.s3.trim_fade)] *= self.s3.trim_fade.numpy()
        return x

    def say(self, texts: list[str], tick=lambda p: None) -> list[np.ndarray]:
        parts = [bits(t) for t in texts]
        S = [s for p in parts for s in p]
        best: list = [(99.0, None)] * len(S)
        todo, a = list(range(len(S))), 0.0
        for turn, b in enumerate((0.7, 0.8)):        # الدور الثاني للجمل اللي ما وضحت
            K = self._tokens([S[i] for i in todo] * TAKES, turn, lambda p: tick(a + (b - a) * 0.5 * p))
            for j, k in enumerate(K):
                i = todo[j % len(todo)]
                if len(k) > 3:
                    best[i] = min(best[i], (self.ear.miss(S[i], self._sound(k, 3), RATE), k), key=lambda q: q[0])        # تسجيل سريع يكفي للسمع
                tick(a + (b - a) * (0.5 + 0.5 * (j + 1) / len(K)))
            todo, a = [i for i in todo if best[i][0] > AGAIN], b
            if not todo:
                break
        done = []
        for i, (_, k) in enumerate(best):
            x = self.mark.apply_watermark(self._sound(k, 10), sample_rate=RATE)
            loud = np.flatnonzero(np.abs(x) > 0.012)
            done.append(x[max(0, loud[0] - 900): loud[-1] + 1800].astype(np.float32))
            tick(0.8 + 0.2 * (i + 1) / len(best))
        self.miss = [round(b[0], 2) for b in best]
        it, gap = iter(done), np.zeros(int(GAP * RATE), np.float32)
        return [np.concatenate([q for n, s in enumerate(p) for q in ([gap] if n else []) + [next(it)]]) for p in parts]
