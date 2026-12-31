"""الاتصال بـ Claude مع سقف تكلفة لا ينكسر."""

from __future__ import annotations

import json
import math
import os
import threading
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

from .. import config

T = TypeVar("T", bound=BaseModel)

# دولار لكل مليون رمز (دخول، خروج). أي نموذج مو في الجدول ينحسب بالأغلى.
PRICES = {"claude-opus-5-6": (4.0, 20.0)}
WORST = (10.0, 50.0)


KEY = ""   # من Keychain على الماك (coach/key.py). ما نحطه في البيئة عشان ما تاخذه البرامج اللي نشغلها


class OverBudget(RuntimeError):
    pass


class CoachError(RuntimeError):
    """رسالة عربية تنعرض للمستخدم."""


def available() -> bool:
    return bool(KEY or os.environ.get("ANTHROPIC_API_KEY"))


def image_tokens(w: int, h: int) -> int:
    return math.ceil(w / 28) * math.ceil(h / 28)


def usd(model: str, usage) -> float:
    i, o = PRICES.get(model, WORST)
    g = lambda k: getattr(usage, k, 0) or 0
    return (g("input_tokens") * i + g("cache_creation_input_tokens") * i * 1.25 + g("cache_read_input_tokens") * i * 0.1 + g("output_tokens") * o) / 1e6


class Budget:
    """نحجز أسوأ تكلفة ممكنة قبل كل طلب، فما نقدر نتجاوز السقف حتى مع طلبات متوازية."""

    def __init__(self, limit: float | None = None):
        self.limit = config.BUDGET_USD if limit is None else limit
        self.spent = 0.0
        self.held = 0.0
        self.calls = self.tokens_in = self.tokens_out = 0
        self._lock = threading.Lock()

    def hold(self, worst: float) -> float:
        with self._lock:
            if self.spent + self.held + worst > self.limit:
                raise OverBudget(f"وصلنا سقف التكلفة ({self.limit:.2f}$)")
            self.held += worst
            return worst

    def settle(self, held: float, actual: float) -> None:
        with self._lock:
            self.held -= held
            self.spent += actual
            self.calls += 1

    def count(self, a: int, b: int) -> None:
        with self._lock:
            self.tokens_in += a
            self.tokens_out += b


class Claude:
    def __init__(self, budget: Budget, client: anthropic.Anthropic | None = None, model: str | None = None):
        self.budget = budget
        self.model = model or config.CLAUDE_MODEL
        self.client = client or anthropic.Anthropic(api_key=KEY or None, max_retries=4, timeout=300)

    def ask(self, system: str, content: list[dict], schema: type[T], max_tokens: int, effort: str, est_input: int) -> T:
        """طلب واحد بشكل محدد."""
        r = self._send("parse", system, [{"role": "user", "content": content}], max_tokens, effort, est_input, output_format=schema)
        if r.stop_reason != "end_turn" or r.parsed_output is None:
            raise CoachError(f"رد المحلل ما اكتمل ({r.stop_reason}).")
        return r.parsed_output

    def say(self, system: str, turns: list[dict], max_tokens: int, effort: str, est_input: int) -> str:
        """رد مكتوب في محادثة."""
        r = self._send("create", system, turns, max_tokens, effort, est_input)
        text = "".join(b.text for b in r.content if b.type == "text").strip()
        if not text:
            raise CoachError(f"الرد ما اكتمل ({r.stop_reason}).")
        return text

    def _send(self, how: str, system: str, messages: list[dict], max_tokens: int, effort: str, est_input: int, **kw):
        """لو رفض النموذج الأساسي، الخدمة نفسها تحوله لنموذج بديل (fallbacks)."""
        i, o = PRICES.get(self.model, WORST)
        held = self.budget.hold((est_input * i * 1.25 + max_tokens * o) / 1e6)
        cost = 0.0
        try:
            r = getattr(self.client.beta.messages, how)(
                model=self.model, max_tokens=max_tokens, betas=["server-side-fallback-2026-07-01"], fallbacks="default",
                system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
                messages=messages, output_config={"effort": effort}, **kw,
            )
            cost = usd(r.model, r.usage)
            g = lambda k: getattr(r.usage, k, 0) or 0
            self.budget.count(g("input_tokens") + g("cache_creation_input_tokens") + g("cache_read_input_tokens"), g("output_tokens"))
            if r.stop_reason == "refusal":
                raise CoachError("المحلل رفض هذا الجزء.")
            return r
        except (ValidationError, json.JSONDecodeError) as e:
            cost = cost or held  # ما نعرف التكلفة الفعلية، فنحسب الأسوأ
            raise CoachError("رد المحلل بشكل غير متوقع.") from e
        except anthropic.AuthenticationError as e:
            raise CoachError("مفتاح Claude غير صحيح أو مو مضاف.") from e
        except anthropic.PermissionDeniedError as e:
            raise CoachError("المفتاح ما عنده صلاحية لهذا النموذج.") from e
        except anthropic.RateLimitError as e:
            raise CoachError("وصلنا حد الاستخدام في Claude. جرب بعد شوي.") from e
        except anthropic.APIStatusError as e:
            if e.status_code == 400 and "credit" in str(e).lower():
                raise CoachError("رصيد Claude API خلص.") from e
            raise CoachError(f"خطأ من Claude ({e.status_code}).") from e
        except anthropic.APIConnectionError as e:
            raise CoachError("ما قدرنا نتصل بـ Claude.") from e
        finally:
            self.budget.settle(held, cost)
