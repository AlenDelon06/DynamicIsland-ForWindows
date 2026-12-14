"""Часы для Dynamic Island. Белый текст, сдвиг левее в свёрнутом виде."""

from PyQt6.QtCore import QTimer, QTime, QRectF, Qt
from PyQt6.QtGui import QPainter, QColor, QFont

from .base import IslandWidget
import config


class Clock(IslandWidget):
    name = "clock"

    def __init__(self):
        super().__init__()
        self._now = QTime.currentTime()
        self._font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.CLOCK_FONT_SIZE,
            self._weight_from_name(config.CLOCK_FONT_WEIGHT),
        )
        self._timer = QTimer()
        self._timer.setInterval(config.CLOCK_TICK_INTERVAL)
        self._timer.timeout.connect(self._tick)
        self._owner = None

    def set_owner(self, owner) -> None:
        self._owner = owner

    def activate(self) -> None:
        super().activate()
        self._now = QTime.currentTime()
        self._timer.start()

    def deactivate(self) -> None:
        super().deactivate()
        self._timer.stop()

    def _tick(self) -> None:
        self._now = QTime.currentTime()
        if self._owner is not None:
            self._owner.update()

    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if alpha <= 0.0:
            return
        a = int(max(0.0, min(1.0, alpha)) * 255)
        if a <= 0:
            return

        # ← вот здесь сдвиг левее
        rect = rect.translated(config.CLOCK_OFFSET_X, 0)

        text = self._now.toString(config.CLOCK_FORMAT)
        painter.setFont(self._font)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text)
        x = rect.left() + (rect.width() - tw) / 2.0
        y = rect.top() + (rect.height() + fm.ascent() - fm.descent()) / 2.0

        r, g, b = config.CLOCK_TEXT_COLOR
        painter.setPen(QColor(r, g, b, a))
        painter.drawText(QRectF(x, y - fm.ascent(), tw, fm.height()),
                         Qt.AlignmentFlag.AlignLeft, text)

    @staticmethod
    def _weight_from_name(name: str) -> QFont.Weight:
        return {
            "Thin": QFont.Weight.Thin,
            "Light": QFont.Weight.Light,
            "Normal": QFont.Weight.Normal,
            "Medium": QFont.Weight.Medium,
            "DemiBold": QFont.Weight.DemiBold,
            "Bold": QFont.Weight.Bold,
            "Black": QFont.Weight.Black,
        }.get(name, QFont.Weight.Normal)