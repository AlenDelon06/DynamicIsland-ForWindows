"""
Адаптер BassAnalyzer → интерфейс AudioAnalyzer (get_bass()).
LampController вызывает get_bass(), адаптер возвращает bass_curve
для текущего трека и позиции. Если bass_curve нет — BPM fallback.

island вызывает:
    set_track(track_id)   — при смене трека
    set_position(pos_ms)  — при обновлении позиции
"""

import math
import time

import config
from bass_analyzer import BassAnalyzer


class BassAdapter:
    def __init__(self, bass_analyzer: BassAnalyzer):
        self._bass = bass_analyzer
        self._track_id: str | None = None
        self._pos_ms: float = 0.0
        self._t0 = time.monotonic()

    def set_track(self, track_id: str | None) -> None:
        self._track_id = str(track_id) if track_id else None
        self._pos_ms = 0.0
        self._t0 = time.monotonic()

    def set_position(self, pos_ms: float) -> None:
        self._pos_ms = max(0.0, float(pos_ms))

    def get_bass(self) -> float:
        if self._track_id is not None and self._bass.has_curve(self._track_id):
            return self._bass.get_bass_at(self._track_id, self._pos_ms)

        # BPM fallback (синус 120 BPM)
        elapsed = time.monotonic() - self._t0
        bpm = max(1.0, config.PARTY_BPM)
        phase = (elapsed * bpm / 60.0) % 1.0
        return 0.5 - 0.5 * math.cos(phase * 2.0 * math.pi)

    def available(self) -> bool:
        return True