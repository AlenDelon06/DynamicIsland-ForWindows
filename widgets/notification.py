"""Уведомление: slide сверху + scale, белый текст."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QPainter, QColor, QFont

from .base import IslandWidget
import config


class Notification(IslandWidget):
    name = "notification"

    def __init__(self):
        super().__init__()
        self._text = ""
        self._font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.NOTIFICATION_FONT_SIZE,
            self._weight(config.NOTIFICATION_FONT_WEIGHT),
        )

    def set_text(self, text: str) -> None:
        self._text = text

    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if not self._text or alpha <= 0.0:
            return
        a = max(0.0, min(1.0, alpha))
        if int(a * 255) <= 0:
            return

        painter.setFont(self._font)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        fm = painter.fontMetrics()
        avail = rect.width() - 2 * config.NOTIFICATION_PADDING
        text = self._text
        if fm.horizontalAdvance(text) > avail:
            while text and fm.horizontalAdvance(text + "…") > avail:
                text = text[:-1]
            text += "…"

        tw = fm.horizontalAdvance(text)

        # slide сверху + scale
        slide = (1.0 - a) * config.NOTIFY_SLIDE_PX
        scale = config.NOTIFY_SCALE_FROM + (1.0 - config.NOTIFY_SCALE_FROM) * a

        cx = rect.left() + rect.width() / 2.0
        cy = rect.top() + rect.height() / 2.0 + slide
        x = cx - tw * scale / 2.0
        y = cy + fm.ascent() * scale / 2.0

        r, g, b = config.NOTIFICATION_TEXT_COLOR
        painter.setPen(QColor(r, g, b, int(a * 255)))
        painter.drawText(
            QRectF(x, y - fm.ascent(), tw * scale, fm.height() * scale),
            Qt.AlignmentFlag.AlignLeft, text,
        )

    @staticmethod
    def _weight(name: str) -> QFont.Weight:
        return {
            "Thin": QFont.Weight.Thin,
            "Light": QFont.Weight.Light,
            "Normal": QFont.Weight.Normal,
            "Medium": QFont.Weight.Medium,
            "DemiBold": QFont.Weight.DemiBold,
            "Bold": QFont.Weight.Bold,
            "Black": QFont.Weight.Black,
        }.get(name, QFont.Weight.Normal)