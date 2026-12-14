"""
Погодный индикатор в свёрнутом виде: анимированная иконка + температура.
"""

import time

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QPainter, QColor, QFont

from .base import IslandWidget
from .weather_icon import draw_weather_icon
import config


class WeatherWidget(IslandWidget):
    name = "weather"

    def __init__(self):
        super().__init__()
        self._owner = None
        self._code: int | None = None
        self._temp: float | None = None
        self._prev_temp: float | None = None

        self._temp_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.WEATHER_TEMP_FONT_SIZE,
            QFont.Weight.DemiBold,
        )

        self._t0 = time.monotonic()
        self._anim_timer = QTimer()
        self._anim_timer.setInterval(config.WEATHER_ICON_TICK_MS)
        self._anim_timer.timeout.connect(self._tick_anim)

        self._temp_roll = 1.0
        self._temp_roll_timer = QTimer()
        self._temp_roll_timer.setInterval(config.ANIM_TICK_INTERVAL)
        self._temp_roll_timer.timeout.connect(self._tick_temp_roll)

    def set_owner(self, owner) -> None:
        self._owner = owner
        if config.WEATHER_ENABLED and config.WEATHER_ICON_ANIM_ENABLED:
            self._anim_timer.start()

    def set_weather(self, code: int | None, temp: float | None) -> None:
        if temp is not None and self._temp is not None \
                and abs(temp - self._temp) >= 0.5:
            self._prev_temp = self._temp
            self._temp_roll = 0.0
            if not self._temp_roll_timer.isActive():
                self._temp_roll_timer.start()
        self._code = code
        self._temp = temp
        if self._owner is not None:
            self._owner.update()

    def _tick_anim(self) -> None:
        if self._owner is None or not self._owner.isVisible():
            return
        # иконка видна только в свёрнутом виде
        if getattr(self._owner, "_progress", 0.0) >= 0.5:
            return
        self._owner.update()

    def _tick_temp_roll(self) -> None:
        step = config.ANIM_TICK_INTERVAL / config.WEATHER_TEMP_ROLL_MS
        self._temp_roll += step
        if self._temp_roll >= 1.0:
            self._temp_roll = 1.0
            self._prev_temp = None
            self._temp_roll_timer.stop()
        if self._owner is not None:
            self._owner.update()

    # ------------------------------------------------------------------ #
    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if alpha <= 0.0 or self._code is None or self._temp is None:
            return
        a = max(0.0, min(1.0, alpha))
        if int(a * 255) <= 0:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        painter.setFont(self._temp_font)
        fm = painter.fontMetrics()

        cur_text = f"{self._temp:.0f}°"
        tw = fm.horizontalAdvance(cur_text)

        icon = config.WEATHER_ICON_SIZE
        gap = 4
        total_w = icon + gap + tw
        right = rect.right() - config.WEATHER_RIGHT_MARGIN
        start_x = right - total_w
        cy = rect.top() + rect.height() / 2.0

        icon_rect = QRectF(start_x, cy - icon / 2.0, icon, icon)
        t = time.monotonic() - self._t0
        draw_weather_icon(painter, icon_rect, self._code, a, t, detail=False)

        tx = start_x + icon + gap
        ty = cy + fm.ascent() / 2.0 - fm.descent() / 2.0
        r, g, b = config.WEATHER_TEMP_COLOR

        roll = self._temp_roll
        if roll < 1.0 and self._prev_temp is not None:
            prev_text = f"{self._prev_temp:.0f}°"
            ptw = fm.horizontalAdvance(prev_text)
            old_dy = -roll * fm.height()
            painter.setPen(QColor(r, g, b, int(a * 255 * (1.0 - roll))))
            painter.drawText(
                QRectF(tx, ty - fm.ascent() + old_dy, ptw, fm.height()),
                Qt.AlignmentFlag.AlignLeft, prev_text,
            )
            new_dy = (1.0 - roll) * fm.height()
            painter.setPen(QColor(r, g, b, int(a * 255 * roll)))
            painter.drawText(
                QRectF(tx, ty - fm.ascent() + new_dy, tw, fm.height()),
                Qt.AlignmentFlag.AlignLeft, cur_text,
            )
        else:
            painter.setPen(QColor(r, g, b, int(a * 255)))
            painter.drawText(QRectF(tx, ty - fm.ascent(), tw, fm.height()),
                             Qt.AlignmentFlag.AlignLeft, cur_text)