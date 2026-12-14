"""Экран-заглушка: squircle-иконка, «Скоро», подпись, stagger."""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QPainter, QColor, QBrush, QFont, QPainterPath

from .base import IslandWidget
import config


class PlaceholderApp(IslandWidget):
    name = "placeholder"

    def __init__(self, app_id: str, bg, fg, title: str = None):
        super().__init__()
        self._app_id = app_id
        self._bg = bg
        self._fg = fg
        self._title = title or config.PLACEHOLDER_TITLE

        self._title_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.PLACEHOLDER_TITLE_FONT_SIZE,
            QFont.Weight.DemiBold,
        )
        self._sub_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.PLACEHOLDER_SUBTITLE_FONT_SIZE,
            QFont.Weight.Normal,
        )

    # ------------------------------------------------------------------ #
    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if alpha <= 0.0:
            return
        a = max(0.0, min(1.0, alpha))
        if int(a * 255) <= 0:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        icon = config.PLACEHOLDER_ICON_SIZE
        gap_icon_title = config.PLACEHOLDER_TITLE_GAP
        gap_title_sub = config.PLACEHOLDER_SUBTITLE_GAP

        painter.setFont(self._title_font)
        fm_t = painter.fontMetrics()
        title_h = fm_t.height()

        painter.setFont(self._sub_font)
        fm_s = painter.fontMetrics()
        sub_h = fm_s.height()

        block_h = icon + gap_icon_title + title_h + gap_title_sub + sub_h
        start_y = rect.top() + (rect.height() - block_h) / 2.0

        # stagger: иконка (0), заголовок (1), подпись (2)
        t_icon = self._stagger_local(content_progress, 0)
        t_title = self._stagger_local(content_progress, 1)
        t_sub = self._stagger_local(content_progress, 2)

        icon_x = rect.left() + (rect.width() - icon) / 2.0
        if t_icon > 0:
            slide = (1.0 - t_icon) * config.STAGGER_SLIDE_PX
            icon_rect = QRectF(icon_x, start_y + slide, icon, icon)
            self._draw_icon(painter, icon_rect, a * t_icon)
        else:
            icon_rect = QRectF(icon_x, start_y, icon, icon)

        if t_title > 0:
            slide = (1.0 - t_title) * config.STAGGER_SLIDE_PX
            painter.setFont(self._title_font)
            tw = fm_t.horizontalAdvance(self._title)
            tx = rect.left() + (rect.width() - tw) / 2.0
            ty = icon_rect.bottom() + gap_icon_title + fm_t.ascent() + slide
            tr, tg, tb = config.PLACEHOLDER_TITLE_COLOR
            painter.setPen(QColor(tr, tg, tb, int(a * t_title * 255)))
            painter.drawText(
                QRectF(tx, ty - fm_t.ascent(), tw, fm_t.height()),
                Qt.AlignmentFlag.AlignLeft, self._title,
            )
        else:
            ty = icon_rect.bottom() + gap_icon_title + fm_t.ascent()

        if t_sub > 0:
            slide = (1.0 - t_sub) * config.STAGGER_SLIDE_PX
            painter.setFont(self._sub_font)
            sw = fm_s.horizontalAdvance(config.PLACEHOLDER_SUBTITLE)
            sx = rect.left() + (rect.width() - sw) / 2.0
            sy = (ty + fm_t.descent() + gap_title_sub
                  + fm_s.ascent() + slide)
            sr, sg, sb = config.PLACEHOLDER_SUBTITLE_COLOR
            painter.setPen(QColor(sr, sg, sb, int(a * t_sub * 255)))
            painter.drawText(
                QRectF(sx, sy - fm_s.ascent(), sw, fm_s.height()),
                Qt.AlignmentFlag.AlignLeft, config.PLACEHOLDER_SUBTITLE,
            )

    @staticmethod
    def _stagger_local(cp: float, index: int) -> float:
        if cp >= 1.0:
            return 1.0
        start = min(0.6, index * 0.12)
        span = 0.4
        return max(0.0, min(1.0, (cp - start) / span))

    # ------------------------------------------------------------------ #
    def _draw_icon(self, painter: QPainter, r: QRectF, alpha: float) -> None:
        bg = self._bg
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2], int(alpha * 255))))
        painter.drawRoundedRect(r, config.PLACEHOLDER_ICON_RADIUS,
                                config.PLACEHOLDER_ICON_RADIUS)

        fg = self._fg
        painter.setBrush(QBrush(QColor(fg[0], fg[1], fg[2], int(alpha * 255))))

        cx = r.center().x()
        cy = r.center().y()
        s = r.width() * 0.30

        if self._app_id == "app1":
            path = QPainterPath()
            path.moveTo(cx, cy - s)
            path.lineTo(cx + s, cy)
            path.lineTo(cx, cy + s)
            path.lineTo(cx - s, cy)
            path.closeSubpath()
            painter.drawPath(path)
        else:
            path = QPainterPath()
            path.moveTo(cx, cy - s)
            path.lineTo(cx + s, cy + s * 0.7)
            path.lineTo(cx - s, cy + s * 0.7)
            path.closeSubpath()
            painter.drawPath(path)