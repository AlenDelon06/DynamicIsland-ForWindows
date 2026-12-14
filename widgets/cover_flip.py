"""Общая отрисовка squircle-обложки с flip-анимацией."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QPixmap
)

import config


def draw_flip_cover(painter: QPainter, r: QRectF, alpha: float,
                    current: QPixmap | None, prev: QPixmap | None,
                    flip_progress: float, radius: float,
                    fallback_font_scale: float = 0.5,
                    border_alpha: int = 20) -> None:
    """
    Рисует обложку с flip-анимацией.
    current/prev — QPixmap (или None), flip_progress 0..1.
    fallback_font_scale — размер «♪» относительно высоты (0.5 для плеера, 0.55 для pulse).
    border_alpha — альфа обводки (у pulse она ярче при hover, передаётся снаружи).
    """
    if alpha <= 0.0:
        return

    path = QPainterPath()
    path.addRoundedRect(r, radius, radius)

    painter.save()
    painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    t = flip_progress
    if t < 0.5:
        pm = prev
        sx = 1.0 - t * 2.0
    else:
        pm = current
        sx = (t - 0.5) * 2.0
    sx = max(0.0, min(1.0, sx))

    zoom = 1.0 + (config.COVER_FLIP_ZOOM - 1.0) * (1.0 - abs(2.0 * t - 1.0))

    if sx > 0.001:
        cx = r.center().x()
        cy = r.center().y()
        painter.translate(cx, cy)
        painter.scale(sx * zoom, zoom)
        painter.translate(-cx, -cy)

        if pm is not None and not pm.isNull():
            side = min(pm.width(), pm.height())
            src = QRectF(
                (pm.width() - side) / 2.0,
                (pm.height() - side) / 2.0,
                side, side,
            )
            painter.setOpacity(alpha)
            painter.drawPixmap(r, pm, src)
            painter.setOpacity(1.0)
        else:
            bg = config.APP_MEDIA_BG
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                          int(alpha * 255))))
            painter.drawRect(r)

            fg = config.APP_MEDIA_FG
            font = QFont(config.CLOCK_FONT_FAMILY,
                         int(r.height() * fallback_font_scale),
                         QFont.Weight.Bold)
            painter.setFont(font)
            fm = painter.fontMetrics()
            text = "♪"
            tw = fm.horizontalAdvance(text)
            x = r.left() + (r.width() - tw) / 2.0
            y = r.top() + (r.height() + fm.ascent() - fm.descent()) / 2.0
            painter.setPen(QColor(fg[0], fg[1], fg[2], int(alpha * 255)))
            painter.drawText(QRectF(x, y - fm.ascent(), tw, fm.height()),
                             Qt.AlignmentFlag.AlignLeft, text)

    painter.restore()

    # обводка
    painter.setPen(QPen(QColor(255, 255, 255, border_alpha), 0.8))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)