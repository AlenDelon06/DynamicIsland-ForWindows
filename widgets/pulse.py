"""
Индикатор слева в свёрнутом острове:
    - пульсирующая точка (нет трека / нет обложки),
    - миниатюрная squircle-обложка (есть трек с обложкой).
При смене обложки — переворот; при hover — увеличение; при клике — отскок.
"""

import math
import time

from PyQt6.QtCore import QTimer, QRectF, Qt
from PyQt6.QtGui import (
    QPainter, QColor, QBrush, QPen, QPixmap,
    QRadialGradient, QLinearGradient, QPainterPath
)

from .base import IslandWidget
from .cover_flip import draw_flip_cover
from .color_utils import dominant_color, boost, ensure_visible
import config


class PulseDot(IslandWidget):
    name = "pulse"

    def __init__(self):
        super().__init__()
        self._t0 = time.monotonic()
        self._timer = QTimer()
        self._timer.setInterval(config.PULSE_TICK_INTERVAL)
        self._timer.timeout.connect(self._tick)
        self._owner = None

        self._cover: QPixmap | None = None
        self._cover_url: str | None = None
        self._prev_cover: QPixmap | None = None
        self._flip_progress = 1.0
        self._accent: tuple[int, int, int] = (180, 180, 190)

        self._flip_timer = QTimer()
        self._flip_timer.setInterval(config.COVER_FLIP_TICK_MS)
        self._flip_timer.timeout.connect(self._tick_flip)

        self._hover_target = 0.0
        self._hover_value = 0.0
        self._hover_timer = QTimer()
        self._hover_timer.setInterval(config.ANIM_TICK_INTERVAL)
        self._hover_timer.timeout.connect(self._tick_hover)

        self._bounce_progress = 1.0
        self._bounce_timer = QTimer()
        self._bounce_timer.setInterval(config.ANIM_TICK_INTERVAL)
        self._bounce_timer.timeout.connect(self._tick_bounce)

    def set_owner(self, owner) -> None:
        self._owner = owner

    def accent(self) -> tuple[int, int, int]:
        return self._accent

    def activate(self) -> None:
        super().activate()
        self._t0 = time.monotonic()
        self._timer.start()
        if (self._cover is not None or self._prev_cover is not None) \
                and self._flip_progress < 1.0 \
                and not self._flip_timer.isActive():
            self._flip_timer.start()

    def deactivate(self) -> None:
        super().deactivate()
        self._timer.stop()
        self._flip_timer.stop()
        self._hover_timer.stop()
        self._bounce_timer.stop()

    def _tick(self) -> None:
        if self._owner is not None:
            self._owner.update()

    def _tick_flip(self) -> None:
        step = config.COVER_FLIP_TICK_MS / config.COVER_FLIP_DURATION_MS
        self._flip_progress += step
        if self._flip_progress >= 1.0:
            self._flip_progress = 1.0
            self._prev_cover = None
            self._flip_timer.stop()
        if self._owner is not None:
            self._owner.update()

    def _tick_hover(self) -> None:
        dt = config.ANIM_TICK_INTERVAL / max(1, config.COMPACT_COVER_HOVER_MS)
        target = self._hover_target
        v = self._hover_value
        if abs(v - target) < 0.01:
            self._hover_value = target
            self._hover_timer.stop()
            return
        self._hover_value = v + (target - v) * min(1.0, dt * 4.0)
        if self._owner is not None:
            self._owner.update()

    def _tick_bounce(self) -> None:
        step = config.ANIM_TICK_INTERVAL / 240.0
        self._bounce_progress += step
        if self._bounce_progress >= 1.0:
            self._bounce_progress = 1.0
            self._bounce_timer.stop()
        if self._owner is not None:
            self._owner.update()

    # ------------------------------------------------------------------ #
    def expect_cover(self, url: str | None) -> None:
        if self._cover is None and self._cover_url == url:
            return
        self._prev_cover = self._cover
        self._cover = None
        self._cover_url = url
        self._start_flip()

    def set_cover(self, pixmap: QPixmap | None, url: str | None = None) -> None:
        if url is not None and url != self._cover_url:
            return
        if pixmap is self._cover:
            return

        if pixmap is None or pixmap.isNull():
            self._prev_cover = None
            self._cover = None
            if url is not None:
                self._cover_url = url
            self._flip_progress = 1.0
            self._flip_timer.stop()
            if self._owner is not None:
                self._owner.update()
            return

        self._prev_cover = self._cover
        self._cover = pixmap
        if url is not None:
            self._cover_url = url
        self._accent = boost(ensure_visible(dominant_color(pixmap)), 1.15)
        self._start_flip()

    def clear_cover(self) -> None:
        if self._cover is None and self._cover_url is None:
            return
        self._prev_cover = self._cover
        self._cover = None
        self._cover_url = None
        self._accent = (180, 180, 190)
        self._start_flip()

    def _start_flip(self) -> None:
        self._flip_progress = 0.0
        self._flip_timer.start()
        if self._owner is not None:
            self._owner.update()

    def has_cover(self) -> bool:
        return self._cover is not None and not self._cover.isNull()

    def cover_rect(self, rect: QRectF) -> QRectF:
        cs = config.COMPACT_COVER_SIZE
        cx = rect.left() + config.PULSE_LEFT_MARGIN
        cy = rect.top() + (rect.height() - cs) / 2.0
        return QRectF(cx, cy, cs, cs)

    def set_hover(self, on: bool) -> None:
        target = 1.0 if on else 0.0
        if abs(target - self._hover_value) < 0.001 \
                and not self._hover_timer.isActive():
            return
        self._hover_target = target
        if not self._hover_timer.isActive():
            self._hover_timer.start()

    def press_bounce(self) -> None:
        self._bounce_progress = 0.0
        if not self._bounce_timer.isActive():
            self._bounce_timer.start()

    # ------------------------------------------------------------------ #
    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if not config.PULSE_ENABLED or alpha <= 0.0:
            return

        has_cur = (self._cover is not None and not self._cover.isNull())
        has_prev = (self._prev_cover is not None and not self._prev_cover.isNull())

        if has_cur or has_prev:
            self._draw_cover(painter, rect, alpha)
            return

        # нет обложки — пульс
        elapsed = (time.monotonic() - self._t0) * 1000.0
        phase = (elapsed % config.PULSE_PERIOD_MS) / config.PULSE_PERIOD_MS
        wave = 0.5 - 0.5 * math.cos(phase * 2.0 * math.pi)

        r = config.PULSE_RADIUS + config.PULSE_RADIUS_AMPLITUDE * wave
        a = (config.PULSE_ALPHA_MIN
             + (config.PULSE_ALPHA_MAX - config.PULSE_ALPHA_MIN) * wave)
        a = int(a * max(0.0, min(1.0, alpha)))

        cx = rect.left() + config.PULSE_LEFT_MARGIN + r
        cy = rect.top() + rect.height() / 2.0
        ellipse = QRectF(cx - r, cy - r, 2 * r, 2 * r)

        cr, cg, cb = config.PULSE_COLOR
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(cr, cg, cb, a)))
        painter.drawEllipse(ellipse)

    # ------------------------------------------------------------------ #
    def _draw_cover(self, painter: QPainter, rect: QRectF,
                    alpha: float) -> None:
        r = self.cover_rect(rect)

        hover_scale = 1.0 + (config.COMPACT_COVER_HOVER_SCALE - 1.0) * self._hover_value
        bp = self._bounce_progress
        bounce = 1.0 - 0.08 * math.sin(bp * math.pi) if bp < 1.0 else 1.0

        scale = hover_scale * bounce
        if abs(scale - 1.0) > 0.001:
            c = r.center()
            w = r.width() * scale
            h = r.height() * scale
            r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

        # усиленное свечение в цвете обложки
        if int(alpha * 255) > 0:
            glow = QRadialGradient(r.center(), r.width() * 1.1)
            ar, ag, ab = self._accent
            glow.setColorAt(0.0, QColor(ar, ag, ab, int(90 * alpha)))
            glow.setColorAt(0.55, QColor(ar, ag, ab, int(50 * alpha)))
            glow.setColorAt(1.0, QColor(ar, ag, ab, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(r.adjusted(-10, -10, 10, 10))

        border_alpha = int(alpha * (20 + 40 * self._hover_value))
        draw_flip_cover(
            painter, r, alpha,
            self._cover, self._prev_cover, self._flip_progress,
            config.COMPACT_COVER_RADIUS,
            fallback_font_scale=0.55,
            border_alpha=border_alpha,
        )

        # стеклянный блик
        path = QPainterPath()
        path.addRoundedRect(r, config.COMPACT_COVER_RADIUS,
                            config.COMPACT_COVER_RADIUS)
        painter.save()
        painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
        gloss = QLinearGradient(r.topLeft(), r.bottomRight())
        gloss.setColorAt(0.0, QColor(255, 255, 255, 0))
        gloss.setColorAt(0.42, QColor(255, 255, 255, int(18 * alpha)))
        gloss.setColorAt(0.50, QColor(255, 255, 255, int(26 * alpha)))
        gloss.setColorAt(0.58, QColor(255, 255, 255, int(8 * alpha)))
        gloss.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(gloss))
        painter.drawRect(r)
        painter.restore()