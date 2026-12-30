"""صوت الكوتش. يشتغل داخل بيئة الاستوديو.

النموذج VoxCPM2 (رخصة Apache-2.0). يسمع مقطع قصير من صوت، ويتكلم به كلام جديد. الصوت واحد من اثنين:
- صوت صاحب الجهاز، محفوظ في مجلد البيانات عنده بس (padel studio --voice).
- أو صوت مصنوع بالكامل من voices.npz، مو تقليد لشخص.

النموذج أحيانًا يغلط في كلمة، أو تطلع فقرة بنغمة غير اللي قبلها. فكل فقرة نسجلها كم مرة مع بعض، ونسمعها (hear.py)،
وناخذ اللي كلامه واضح ونغمته قريبة من الباقي (tone.py).
وفي الأخير نحط علامة مائية ما تنسمع (Perth، رخصة MIT) توضح إن الصوت آلي.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
import types
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from perth import PerthImplicitWatermarker
from safetensors import safe_open

import tone
from swap import swap
from hear import Ear

# voxcpm يستورد مكتبات تدريب وواجهات ما نحتاجها. نفتح مجلده مباشرة وناخذ النموذج بس
if "voxcpm" not in sys.modules:
    p = types.ModuleType("voxcpm")
    p.__path__ = list(importlib.util.find_spec("voxcpm").submodule_search_locations)
    sys.modules["voxcpm"] = p
from voxcpm.model import voxcpm2 as V                                    # noqa: E402
from voxcpm.modules.minicpm4.model import apply_rotary_pos_emb           # noqa: E402

RATE, HEAR = 48000, 16000   # تردد الكلام اللي يطلع، والصوت اللي يسمعه
REPO = ("openbmb/VoxCPM2", "7936080b41163874f38610f46f438e2c0757f9fd")
GET = [(*REPO, n) for n in ("config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json", "audiovae.pth", "model.safetensors")]
NAJDI = [("Wittify/Fasee7-Najdi-Small", "a4eccfab25e49c3a3b67a35f8120e6c22754a390", n) for n in ("lora_config.json", "lora_weights.safetensors")]     # Apache-2.0
STEPS, HOLD = 10, 2.0       # خطوات تنظيف الصوت، وكم يلتزم بالنص والنبرة
TAKES, AGAIN = 3, 1.6       # كم تسجيل لكل فقرة، ومتى نعيدها
MOST, LEAST = 130, 36       # حروف التسجيل الواحد: الطويل يتلخبط، والقصير يغلط فيه
GAP = 0.3                   # سكتة بين تسجيلين في نفس الفقرة، ثواني


def bits(text: str) -> list[str]:
    """الفقرة تسجيل واحد. الطويلة تنقسم عند نهاية جملة، والجملة القصيرة ما تنقال لحالها."""
    out: list[str] = []
    for s in re.split(r"(?<=[.!؟])\s+", text.strip()):
        if out and (len(out[-1]) + len(s) < MOST or min(len(out[-1]), len(s)) < LEAST):
            out[-1] += " " + s
        else:
            out.append(s)
    return out


def hearing(models: Path, c=None):
    """الجزء اللي يحول الصوت لرموز والعكس."""
    c = c or V.VoxCPMConfig.model_validate_json((models / "config.json").read_text(encoding="utf-8"))
    v = V.AudioVAEV2(config=c.audio_vae_config) if c.audio_vae_config else V.AudioVAEV2()
    w = torch.load(models / "audiovae.pth", map_location="cpu", weights_only=True)
    v.load_state_dict(w.get("state_dict", w))
    return v.float().eval(), c.patch_size


@torch.inference_mode()
def learn(models: Path, x: np.ndarray, text: str) -> dict:
    """رموز صوت من تسجيل على 16000. مع نص الكلام يطلع الشبه أقوى، لأن النموذج يكمل على نفس الكلام."""
    v, P = hearing(models)
    n = P * v.chunk_size
    code = lambda pad: v.encode(F.pad(torch.from_numpy(x)[None], pad), HEAR).view(v.latent_dim, -1, P).permute(1, 2, 0).float().numpy()
    z = {"me.ref": code((0, -len(x) % n))}
    return z | {"me.say": code((-len(x) % n, 0)), "me.text": np.array(text.strip() + " ")} if text.strip() else z


def _layers(net, x, A, past, at):
    """طبقات النموذج على دفعة أطوالها مختلفة. A: وين الكلام ووين الحشوة."""
    n, q, _ = x.shape
    t, turn = A.shape[1], net.rope_emb(at) if net.rope_emb is not None else None
    M = A[:, None, None, :].expand(n, 1, q, t)
    if q > 1:
        M = M & torch.ones(q, t, dtype=torch.bool).tril(t - q)[None, None]
    M = M | (torch.arange(t)[None] == torch.arange(t - q, t)[:, None])[None, None]      # الحشوة تشوف نفسها بس، عشان ما يطلع nan
    new = []
    for i, l in enumerate(net.layers):
        a, h = l.self_attn, l.input_layernorm(x)
        Q, K, W = (f(h).view(n, q, k, a.head_dim).transpose(1, 2) for f, k in ((a.q_proj, a.num_heads), (a.k_proj, a.num_key_value_heads), (a.v_proj, a.num_key_value_heads)))
        if turn is not None:
            Q, K = apply_rotary_pos_emb(Q, K, *turn)
        if past:
            K, W = torch.cat([past[i][0], K], 2), torch.cat([past[i][1], W], 2)
        new.append((K, W))
        x = x + a.o_proj(F.scaled_dot_product_attention(Q, K, W, attn_mask=M, enable_gqa=True).transpose(1, 2).reshape(n, q, -1))
        x = x + l.mlp(l.post_attention_layernorm(x))
    return net.norm(x), new


class Voice:
    def __init__(self, models: Path, ear: Path, file: Path, who: str, threads: int = 4, extra: Path | None = None):
        torch.set_num_threads(threads)
        self.fast = torch.cpu._is_amx_tile_supported()         # معالجات فيها AMX أسرع بنص الدقة، والصوت نفسه
        self.kind = torch.bfloat16 if self.fast else torch.float32
        V.pick_runtime_dtype = lambda *_: "bfloat16" if self.fast else "float32"
        c = V.VoxCPMConfig.model_validate_json((models / "config.json").read_text(encoding="utf-8"))
        c.max_length = 64       # يحجز ذاكرة على قده، وإحنا نحسبها بنفسنا
        m = V.VoxCPM2Model(c, V.LlamaTokenizerFast.from_pretrained(models), hearing(models, c)[0], None, device="cpu")
        m = m.to(self.kind)
        m.audio_vae.float()
        with safe_open(models / "model.safetensors", "pt") as f:
            lost = set(f.keys()) ^ {k for k in m.state_dict() if not k.startswith("audio_vae.")}
            if lost:
                raise SystemExit(f"نموذج الصوت مو كامل: {sorted(lost)[:3]}")
            have = dict(m.named_parameters()) | dict(m.named_buffers())
            for k in f.keys():
                have[k].data.copy_(f.get_tensor(k))
            if extra:
                self._dialect(have, extra)
        self.m, self.ear, self.mark = m.eval(), Ear(ear), PerthImplicitWatermarker()
        z = np.load(file)
        self.ref = torch.from_numpy(z[f"{who}.ref"].astype(np.float32))
        self.said = torch.from_numpy(z[f"{who}.say"].astype(np.float32)) if f"{who}.say" in z else self.ref[:0]
        self.text = str(z[f"{who}.text"]) if f"{who}.text" in z else ""

    @staticmethod
    @torch.inference_mode()
    def _dialect(have: dict, at: Path) -> None:
        """تعديل صغير (LoRA) على النموذج يقربه من لهجة. مثل Fasee7 النجدي (Apache-2.0)."""
        c = json.loads((at / "lora_config.json").read_text(encoding="utf-8"))["lora_config"]
        with safe_open(at / "lora_weights.safetensors", "pt") as f:
            for k in f.keys():
                if k.endswith(".lora_A"):
                    w = have[k.removesuffix("lora_A") + "weight"].data
                    w += (f.get_tensor(k[:-1] + "B").float() @ f.get_tensor(k).float() * (c["alpha"] / c["r"])).to(w.dtype)

    @torch.inference_mode()
    def _codes(self, texts: list[str], seed: int, tick) -> list[torch.Tensor]:
        """رموز الصوت لكل النصوص مع بعض. نفس توليد VoxCPM2، بس دفعة وحدة، واللي يخلص يطلع من الدفعة."""
        torch.manual_seed(seed)
        m, E = self.m, []
        P, D, r, s = m.patch_size, m.audio_vae.latent_dim, self.ref, self.said
        for t in texts:
            k = torch.tensor([m.ref_audio_start_token, *[0] * len(r), m.ref_audio_end_token, *m.text_tokenizer(self.text + t), m.audio_start_token, *[0] * len(s)])
            f, a = torch.zeros(len(k), P, D), torch.zeros(len(k), dtype=torch.bool)
            f[1: 1 + len(r)], a[1: 1 + len(r)] = r, True
            if len(s):
                f[-len(s):], a[-len(s):] = s, True
            E.append((k, f, a))
        n, w = len(E), max(len(k) for k, _, _ in E)
        left = lambda t: F.pad(t, (0, 0) * (t.dim() - 1) + (w - len(t), 0))
        K, X, R = torch.stack([left(k) for k, _, _ in E]), torch.stack([left(f) for _, f, _ in E]).to(self.kind), torch.stack([left(a) for _, _, a in E])[..., None]
        A = torch.stack([left(torch.ones(len(k), dtype=torch.bool)) for k, _, _ in E])
        e = m.enc_to_lm_proj(m.feat_encoder(X))
        h, c1 = _layers(m.base_lm, torch.where(R, e, m.base_lm.embed_tokens(K)), A, None, torch.arange(w))
        h = torch.where(R, m.fsq_layer(h), h)
        g, c2 = _layers(m.residual_lm, m.fusion_concat_proj(torch.cat([h, e * R], -1)), A, None, torch.arange(w))
        h, g, last = h[:, -1], g[:, -1], X[:, -1]
        row, out = torch.arange(n), [[] for _ in E]
        most = torch.tensor([int(len(t) / 9 * 6.25 + 6) for t in texts])
        for i in range(int(most.max())):
            y = m.feat_decoder(mu=torch.cat([m.lm_to_dit_proj(h), m.res_to_dit_proj(g)], -1), patch_size=P, cond=last.transpose(1, 2).contiguous(), n_timesteps=STEPS, cfg_value=HOLD).transpose(1, 2)
            for j, q in enumerate(row.tolist()):
                out[q].append(y[j].float())
            end = (m.stop_head(m.stop_actn(m.stop_proj(h))).argmax(-1) == 1) & (i > 2) | (i >= most[row] - 1)
            tick(max(i / int(most.max()), (n - len(row) + int(end.sum())) / n) if not end.all() else 1.0)
            if end.all():
                break
            if end.any():
                k = (~end).nonzero()[:, 0]
                row, y, A = row[k], y[k], A[k]
                c1, c2 = ([(a[k], b[k]) for a, b in c] for c in (c1, c2))
            A, at, last = F.pad(A, (0, 1), value=True), torch.tensor([w + i]), y
            e = m.enc_to_lm_proj(m.feat_encoder(y[:, None]))
            h, c1 = _layers(m.base_lm, e, A, c1, at)
            h = m.fsq_layer(h)
            g, c2 = _layers(m.residual_lm, m.fusion_concat_proj(torch.cat([h, e], -1)), A, c2, at)
            h, g = h[:, 0], g[:, 0]
        return [torch.stack(o).reshape(-1, D).T[None] for o in out]

    @torch.inference_mode()
    def _sound(self, z: torch.Tensor) -> np.ndarray:
        with self.m.audio_vae.streaming_decode() as v, torch.autocast("cpu", torch.bfloat16, enabled=self.fast):
            return torch.cat([v.decode_chunk(z[..., i: i + 16]).float() for i in range(0, z.shape[2], 16)], -1)[0, 0].numpy()

    def say(self, texts: list[str], tick=lambda p: None, words: dict[str, str] | None = None) -> list[np.ndarray]:
        """words: كلمات تنكتب للنموذج بشكل ثاني (الإنجليزي بحروفه). فحص الوضوح يبقى على النص العربي."""
        parts = [bits(t) for t in texts]
        S = [s for p in parts for s in p]
        takes: list[list[tuple]] = [[] for _ in S]      # لكل فقرة: (غلط النطق، نغمته، الصوت)
        todo, a = list(range(len(S))), 0.0
        for turn, b in enumerate((0.7, 0.95)):          # الدور الثاني للفقرات اللي ما وضحت، أو نغمتها بعيدة عن الباقي
            K = self._codes([swap(S[i], words or {}) for i in todo] * TAKES, turn, lambda p: tick(a + (b - a) * 0.8 * p))
            for j, z in enumerate(K):
                i, x = todo[j % len(todo)], self._sound(z)
                takes[i].append((self.ear.miss(S[i], x, RATE), tone.pitch(x, RATE), x))
                tick(a + (b - a) * (0.8 + 0.2 * (j + 1) / len(K)))
            pick, aim = tone.choose([[q[:2] for q in t] for t in takes])
            best = [t[k] for t, k in zip(takes, pick)]
            todo, a = [i for i, q in enumerate(best) if q[0] > AGAIN or tone.apart(q[1], aim) > tone.OFF], b
            if not todo:
                break
        self.miss = [round(b[0], 2) for b in best]
        it, gap = iter([tone.even(self.mark.apply_watermark(x, sample_rate=RATE)) for *_, x in best]), np.zeros(int(GAP * RATE), np.float32)
        tick(1.0)
        return [np.concatenate([q for n, s in enumerate(p) for q in ([gap] if n else []) + [next(it)]]) for p in parts]
