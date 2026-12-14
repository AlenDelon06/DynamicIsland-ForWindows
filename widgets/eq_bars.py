"""
Эквалайзер справа в свёрнутом острове: 6 динамических полосок.
При паузе — плавное затухание до минимума.
Цвет полосок — акцентный цвет обложки (по умолчанию белый).
"""

import math
import time

from PyQt6.QtCore import QTimer, QRectF, Qt
from PyQt6.QtGui import QPainter, QColor, QBrush

from .base import IslandWidget
import config


class EqBars(IslandWidget):
    name = "eq_bars"

    def __init__(self):
        super().__init__()
        self._owner = None
        self._is_playing = False
        self._accent: tuple[int, int, int] = (255, 255, 255)

        self._t0 = time.monotonic()
        self._timer = QTimer()
        self._timer.setInterval(config.EQ_TICK_INTERVAL)
        self._timer.timeout.connect(self._tick)

        self._phases = [0.0, 1.7, 3.1, 0.9, 2.4, 4.0]
        self._amp_factors = [1.0, 0.75, 0.9, 0.6, 1.05, 0.8]

        self._energy = 1.0
        self._energy_target = 1.0
        self._energy_timer = QTimer()
        self._energy_timer.setInterval(config.ANIM_TICK_INTERVAL)
        self._energy_timer.timeout.connect(self._tick_energy)

    def set_owner(self, owner) -> None:
        self._owner = owner

    def set_accent(self, color: tuple[int, int, int]) -> None:
        self._accent = color

    def activate(self) -> None:
        super().activate()
        self._t0 = time.monotonic()
        self._energy = self._energy_target
        if self._is_playing:
            self._timer.start()

    def deactivate(self) -> None:
        super().deactivate()
        self._timer.stop()
        self._energy_timer.stop()

    def set_playing(self, playing: bool) -> None:
        if playing and not self._is_playing:
            self._t0 = time.monotonic()
            self._energy_target = 1.0
            if self.is_active:
                self._timer.start()
            if not self._energy_timer.isActive():
                self._energy_timer.start()
        elif not playing and self._is_playing:
            self._energy_target = 0.0
            self._timer.stop()
            if not self._energy_timer.isActive():
                self._energy_timer.start()
        self._is_playing = playing
        if self._owner is not None:
            self._owner.update()

    def _tick(self) -> None:
        if not self._is_playing:
            self._timer.stop()
            return
        if self._owner is not None:
            self._owner.update()

    def _tick_energy(self) -> None:
        dt = config.ANIM_TICK_INTERVAL / 300.0
        v = self._energy
        target = self._energy_target
        if abs(v - target) < 0.01:
            self._energy = target
            self._energy_timer.stop()
        else:
            self._energy = v + (target - v) * min(1.0, dt * 5.0)
        if self._owner is not None:
            self._owner.update()

    # ------------------------------------------------------------------ #
    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if alpha <= 0.0:
            return
        a = max(0.0, min(1.0, alpha))
        if int(a * 255) <= 0:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        n = config.EQ_BARS
        bw = config.EQ_BAR_WIDTH
        gap = config.EQ_BAR_GAP
        total_w = n * bw + (n - 1) * gap
        ex = rect.right() - config.EQ_RIGHT_MARGIN - total_w
        ey = rect.top() + rect.height() / 2.0

        elapsed = (time.monotonic() - self._t0) * 1000.0
        base_phase = (elapsed / config.EQ_PERIOD_MS) * 2.0 * math.pi

        energy = self._energy
        r, g, b = self._accent

        for i in range(n):
            if self._is_playing or energy > 0.01:
                phase = base_phase + self._phases[i]
                wave = 0.5 - 0.5 * math.cos(phase)
                amp = self._amp_factors[i]
                dynamic = (config.EQ_BAR_MAX_H - config.EQ_BAR_MIN_H) * wave * amp
                h = config.EQ_BAR_MIN_H + dynamic * energy
            else:
                h = config.EQ_BAR_MIN_H

            bx = ex + i * (bw + gap)
            by = ey - h / 2.0
            bar_rect = QRectF(bx, by, bw, h)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(r, g, b, int(a * 230))))
            painter.drawRoundedRect(
                bar_rect, config.EQ_BAR_RADIUS, config.EQ_BAR_RADIUS
            )