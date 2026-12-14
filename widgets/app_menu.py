"""
Меню приложений — squircle-иконки с подписями.
app1 = Приложения (лаунчер), app2 = Погода.
"""

from PyQt6.QtCore import QRectF, Qt, QPointF
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath
)

from .base import IslandWidget
import config


class AppMenu(IslandWidget):
    name = "app_menu"

    APPS = [
        ("media", "Музыка", config.APP_MEDIA_BG, config.APP_MEDIA_FG),
        ("app1", "Приложения", config.APP_PLACEHOLDER1_BG, config.APP_PLACEHOLDER1_FG),
        ("app2", "Погода", config.APP_PLACEHOLDER2_BG, config.APP_PLACEHOLDER2_FG),
    ]

    def __init__(self):
        super().__init__()
        self._on_app_clicked = None
        self._label_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.MENU_LABEL_FONT_SIZE,
            QFont.Weight.Normal,
        )
        self._icon_rects: list[tuple[str, QRectF]] = []
        self._hover_index = -1
        self._hover_anim: dict[int, float] = {}

    def set_on_app_clicked(self, callback):
        self._on_app_clicked = callback

    # ------------------------------------------------------------------ #
    def _layout(self, rect: QRectF):
        n = len(self.APPS)
        icon = config.MENU_ICON_SIZE
        gap = config.MENU_ICON_GAP
        total_w = n * icon + (n - 1) * gap
        start_x = rect.left() + (rect.width() - total_w) / 2.0

        label_h = config.MENU_LABEL_FONT_SIZE + config.MENU_LABEL_GAP + 6
        block_h = icon + label_h
        start_y = rect.top() + (rect.height() - block_h) / 2.0

        self._icon_rects = []
        for i, app in enumerate(self.APPS):
            x = start_x + i * (icon + gap)
            icon_rect = QRectF(x, start_y, icon, icon)
            self._icon_rects.append((app[0], icon_rect))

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

        self._layout(rect)

        n = len(self.APPS)
        for i, (app_id, label, bg, fg) in enumerate(self.APPS):
            icon_rect = self._icon_rects[i][1]

            t = self._stagger_local(content_progress, i, n)
            if t <= 0.0:
                continue
            slide = (1.0 - t) * config.STAGGER_SLIDE_PX
            local_rect = icon_rect.translated(0, slide)

            hov = self._hover_anim.get(i, 0.0)
            scale = 1.0 + (config.MENU_HOVER_SCALE - 1.0) * hov
            c = local_rect.center()
            w = local_rect.width() * scale
            h = local_rect.height() * scale
            local_rect = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                          int(a * t * 255))))
            painter.drawRoundedRect(
                local_rect, config.MENU_ICON_RADIUS, config.MENU_ICON_RADIUS
            )

            if app_id == "media":
                self._draw_note(painter, local_rect, fg, a * t)
            elif app_id == "app2":
                self._draw_weather_icon(painter, local_rect, a * t)
            elif app_id == "app1":
                self._draw_apps_icon(painter, local_rect, fg, a * t)
            else:
                self._draw_placeholder(painter, local_rect, fg, a * t, app_id)

            painter.setFont(self._label_font)
            fm = painter.fontMetrics()
            lw = fm.horizontalAdvance(label)
            lx = local_rect.left() + (local_rect.width() - lw) / 2.0
            ly = local_rect.bottom() + config.MENU_LABEL_GAP + fm.ascent()

            lr, lg, lb = config.MENU_LABEL_COLOR
            painter.setPen(QColor(lr, lg, lb, int(a * t * 255)))
            painter.drawText(QRectF(lx, ly - fm.ascent(), lw, fm.height()),
                             Qt.AlignmentFlag.AlignLeft, label)

    @staticmethod
    def _stagger_local(cp: float, index: int, total: int) -> float:
        if cp >= 1.0:
            return 1.0
        start = min(0.6, index * 0.08)
        span = 0.4
        x = (cp - start) / span
        return max(0.0, min(1.0, x))

    # ------------------------------------------------------------------ #
    def _draw_weather_icon(self, painter: QPainter, r: QRectF,
                           alpha: float) -> None:
        ai = int(alpha * 255)
        cx = r.center().x()
        cy = r.center().y()
        s = r.width() * 0.30

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 204, 0, ai)))
        painter.drawEllipse(QPointF(cx - s * 0.15, cy - s * 0.15),
                            s * 0.55, s * 0.55)

        cloud_color = QColor(255, 255, 255, int(ai * 0.65))
        painter.setBrush(QBrush(cloud_color))
        path = QPainterPath()
        path.addEllipse(QPointF(cx - s * 0.30, cy + s * 0.25),
                        s * 0.35, s * 0.35)
        path.addEllipse(QPointF(cx + s * 0.10, cy + s * 0.05),
                        s * 0.45, s * 0.45)
        path.addEllipse(QPointF(cx + s * 0.45, cy + s * 0.25),
                        s * 0.30, s * 0.30)
        path.addRect(QRectF(cx - s * 0.35, cy + s * 0.22,
                            s * 0.85, s * 0.35))
        painter.drawPath(path)

    # ------------------------------------------------------------------ #
    def _draw_apps_icon(self, painter: QPainter, r: QRectF, color,
                        alpha: float) -> None:
        """Иконка лаунчера: сетка 2×2 квадратиков."""
        ai = int(alpha * 255)
        c = QColor(color[0], color[1], color[2], ai)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(c))

        cx = r.center().x()
        cy = r.center().y()
        s = r.width() * 0.32
        gap = s * 0.18
        sq = (s - gap) / 2.0

        for row in (0, 1):
            for col in (0, 1):
                x = cx - s / 2 + col * (sq + gap)
                y = cy - s / 2 + row * (sq + gap)
                painter.drawRoundedRect(QRectF(x, y, sq, sq), 2.5, 2.5)

    # ------------------------------------------------------------------ #
    def _draw_note(self, painter, r: QRectF, color, alpha: float) -> None:
        font = QFont(config.CLOCK_FONT_FAMILY, int(r.height() * 0.5),
                     QFont.Weight.Bold)
        text = "♪"
        painter.setFont(font)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text)
        x = r.left() + (r.width() - tw) / 2.0
        y = r.top() + (r.height() + fm.ascent() - fm.descent()) / 2.0
        painter.setPen(QColor(color[0], color[1], color[2], int(alpha * 255)))
        painter.drawText(QRectF(x, y - fm.ascent(), tw, fm.height()),
                         Qt.AlignmentFlag.AlignLeft, text)

    def _draw_placeholder(self, painter, r: QRectF, color, alpha: float,
                          app_id: str) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(color[0], color[1], color[2],
                                     int(alpha * 255))))
        cx = r.center().x()
        cy = r.center().y()
        s = r.width() * 0.34

        if app_id == "app1":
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

    # ------------------------------------------------------------------ #
    def on_click(self, x: float, y: float) -> str | None:
        for app_id, icon_rect in self._icon_rects:
            if icon_rect.contains(x, y):
                return app_id
        return None

    def on_hover(self, x: float, y: float) -> None:
        new_index = -1
        for i, (_, icon_rect) in enumerate(self._icon_rects):
            if icon_rect.contains(x, y):
                new_index = i
                break
        if new_index == self._hover_index:
            return
        self._hover_index = new_index
        for i in range(len(self.APPS)):
            self._hover_anim[i] = 1.0 if i == new_index else 0.0