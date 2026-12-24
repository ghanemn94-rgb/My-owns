"""خانة عامة لأي حساس: ساعة أبل الحين، وGarmin أو Wear OS أو حساس مضرب لاحقًا."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import numpy as np


@dataclass
class Reading:
    """t بالثواني من بداية التسجيل. acc تسارع بدون جاذبية (g). gyro دوران (راد/ث)."""

    t: np.ndarray
    acc: np.ndarray
    gyro: np.ndarray
    hr_t: np.ndarray = field(default_factory=lambda: np.zeros(0))
    hr: np.ndarray = field(default_factory=lambda: np.zeros(0))
    device: str = ""

    @property
    def hz(self) -> float:
        return float(1 / np.median(np.diff(self.t))) if len(self.t) > 2 else 0.0


class Source(Protocol):
    name: str

    def matches(self, head: str) -> bool: ...
    def read(self, raw: bytes) -> Reading: ...
