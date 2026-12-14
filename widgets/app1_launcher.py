"""
Экран «Приложения» (app1): список приложений с иконками,
скролл, hover, клик → запуск. Кнопка «+» — подсказка про drag-and-drop.
"""

import os
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt, QFileInfo, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPixmap
)
from PyQt6.QtWidgets import QFileIconProvider

from .base import IslandWidget
from .text_utils import ellipsize
import config


ICON_SIZE = 28
ROW_HEIGHT = 40


class App1Launcher(IslandWidget):
    name = "app1"

    def __init__(self):
        super().__init__()
        self._owner = None

        self._apps: dict[str, str] = {}
        self._names: list[str] = []
        self._icon_cache: dict[str, QPixmap] = {}
        self._icon_provider = QFileIconProvider()

        self._row_rects: list[tuple[int, QRectF]] = []
        self._hover_index = -1
        self._scroll_offset = 0
        self._max_scroll = 0
        self._scrollbar_rect: QRectF | None = None
        self._scrollbar_drag = False

        self._plus_rect: QRectF | None = None
        self._plus_pressed = False

        self._title_font = QFont(
            config.CLOCK_FONT_FAMILY, 11, QFont.Weight.DemiBold,
        )
        self._header_font = QFont(
            config.CLOCK_FONT_FAMILY, 10, QFont.Weight.Normal,
        )
        self._empty_font = QFont(
            config.CLOCK_FONT_FAMILY, 10, QFont.Weight.Normal,
        )

        self._loading = False

    # ------------------------------------------------------------------ #
    def set_owner(self, owner) -> None:
        self._owner = owner

    def set_apps(self, apps: dict[str, str]) -> None:
        self._apps = dict(apps)
        self._names = sorted(self._apps.keys())
        self._hover_index = -1
        self._scroll_offset = 0
        self._loading = False
        if self._owner is not None:
            self._owner.update()

    def set_loading(self) -> None:
        self._loading = True
        if self._owner is not None:
            self._owner.update()

    def get_apps(self) -> dict[str, str]:
        return dict(self._apps)

    # ------------------------------------------------------------------ #
    #  Иконки                                                            #
    # ------------------------------------------------------------------ #
    def _icon_for(self, path: str) -> QPixmap | None:
        if path in self._icon_cache:
            pm = self._icon_cache[path]
            return pm if not pm.isNull() else None
        try:
            info = QFileInfo(path)
            icon = self._icon_provider.icon(info)
            if icon.isNull():
                self._icon_cache[path] = QPixmap()
                return None
            pm = icon.pixmap(ICON_SIZE, ICON_SIZE)
            self._icon_cache[path] = pm
            return pm if not pm.isNull() else None
        except Exception:
            self._icon_cache[path] = QPixmap()
            return None

    # ------------------------------------------------------------------ #
    #  Скролл                                                            #
    # ------------------------------------------------------------------ #
    def on_scroll(self, delta: int) -> None:
        if self._max_scroll <= 0:
            return
        self._scroll_offset -= delta * ROW_HEIGHT
        self._scroll_offset = max(0, min(self._max_scroll, self._scroll_offset))
        if self._owner is not None:
            self._owner.update()

    def on_scrollbar_drag(self, y: float) -> None:
        if not self._scrollbar_drag or self._scrollbar_rect is None:
            return
        if self._max_scroll <= 0:
            return
        r = self._scrollbar_rect
        frac = (y - r.top()) / max(1.0, r.height())
        frac = max(0.0, min(1.0, frac))
        self._scroll_offset = int(round(frac * self._max_scroll))
        if self._owner is not None:
            self._owner.update()

    def on_scrollbar_release(self) -> None:
        self._scrollbar_drag = False

    def is_scrollbar_dragging(self) -> bool:
        return self._scrollbar_drag

    # ------------------------------------------------------------------ #
    #  Отрисовка                                                          #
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
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

        ai = int(a * 255)
        pad = 16

        # заголовок
        painter.setFont(self._header_font)
        painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
        header_y = rect.top() + 34
        painter.drawText(
            QRectF(rect.left() + pad + 30, header_y,
                   rect.width() - 2 * pad - 80, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Приложения",
        )

        # кнопка «+» справа сверху
        plus_size = 24
        plus_x = rect.right() - pad - plus_size
        plus_y = rect.top() + 30
        self._plus_rect = QRectF(plus_x, plus_y, plus_size, plus_size)
        self._draw_plus(painter, self._plus_rect, a)

        if self._loading:
            painter.setFont(self._empty_font)
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
            painter.drawText(
                QRectF(rect.left() + pad, header_y + 40,
                       rect.width() - 2 * pad, 40),
                Qt.AlignmentFlag.AlignCenter,
                "Сканирование…",
            )
            return

        if not self._names:
            painter.setFont(self._empty_font)
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
            painter.drawText(
                QRectF(rect.left() + pad, header_y + 40,
                       rect.width() - 2 * pad, 40),
                Qt.AlignmentFlag.AlignCenter,
                "Нет приложений.\nПеретащите ярлык .exe или .lnk на остров\n"
                "или нажмите + для сканирования.",
            )
            return

        top = header_y + 26
        visible_h = rect.bottom() - top - 8
        total_h = len(self._names) * ROW_HEIGHT
        self._max_scroll = max(0, int(total_h - visible_h))
        self._scroll_offset = max(0, min(self._max_scroll, self._scroll_offset))

        offset = self._scroll_offset
        start_index = max(0, int(offset // ROW_HEIGHT))
        intra = offset - start_index * ROW_HEIGHT

        self._row_rects = []
        idx = start_index
        while idx < len(self._names):
            row_y = top + (idx - start_index) * ROW_HEIGHT - intra
            if row_y + ROW_HEIGHT <= top:
                idx += 1
                continue
            if row_y >= rect.bottom():
                break

            row_rect = QRectF(rect.left() + pad, row_y,
                              rect.width() - 2 * pad - 6, ROW_HEIGHT)
            self._row_rects.append((idx, row_rect))

            name = self._names[idx]
            path = self._apps.get(name, "")

            if idx == self._hover_index:
                hb = config.SEARCH_RESULT_HOVER_BG
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(hb[0], hb[1], hb[2],
                                              int(ai * 0.6))))
                painter.drawRoundedRect(row_rect.adjusted(2, 1, -2, -1), 6, 6)

            icon_x = row_rect.left() + 6
            icon_y = row_y + (ROW_HEIGHT - ICON_SIZE) / 2.0
            icon_rect = QRectF(icon_x, icon_y, ICON_SIZE, ICON_SIZE)

            pm = self._icon_for(path)
            if pm is not None:
                painter.drawPixmap(icon_rect, pm, QRectF(pm.rect()))
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(60, 60, 70, ai)))
                painter.drawRoundedRect(icon_rect, 6, 6)
                painter.setFont(QFont(config.CLOCK_FONT_FAMILY, 12,
                                      QFont.Weight.Bold))
                painter.setPen(QColor(255, 255, 255, ai))
                painter.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter,
                                 name[:1].upper())

            text_x = icon_rect.right() + 10
            text_w = row_rect.right() - text_x - 6

            painter.setFont(self._title_font)
            fm = painter.fontMetrics()
            label = ellipsize(name, fm, text_w)
            ty = row_y + ROW_HEIGHT / 2.0 + fm.ascent() / 2.0 - 1
            painter.setPen(QColor(*config.WEATHER_APP_TEXT, ai))
            painter.drawText(
                QRectF(text_x, ty - fm.ascent(), text_w, fm.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

            idx += 1

        # скроллбар
        self._scrollbar_rect = None
        if self._max_scroll > 0:
            sb_w = 3
            sb_x = rect.right() - 8
            sb_top = top
            sb_h = rect.bottom() - top - 6
            sb_rect = QRectF(sb_x, sb_top, sb_w, sb_h)

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(ai * 0.15))))
            painter.drawRoundedRect(sb_rect, sb_w / 2, sb_w / 2)

            frac = self._scroll_offset / max(1, self._max_scroll)
            thumb_h = max(20.0, sb_h * (visible_h / max(1.0, total_h)))
            thumb_h = min(thumb_h, sb_h)
            thumb_y = sb_top + frac * (sb_h - thumb_h)
            thumb_rect = QRectF(sb_x, thumb_y, sb_w, thumb_h)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(ai * 0.6))))
            painter.drawRoundedRect(thumb_rect, sb_w / 2, sb_w / 2)

            self._scrollbar_rect = sb_rect

    def _draw_plus(self, painter: QPainter, r: QRectF, alpha: float) -> None:
        ai = int(alpha * 255)
        bg = config.MENU_BUTTON_BG
        scale = 0.92 if self._plus_pressed else 1.0
        c = r.center()
        w = r.width() * scale
        h = r.height() * scale
        dr = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2], int(bg[3] * alpha))))
        painter.drawEllipse(dr)

        col = QColor(*config.MENU_BUTTON_COLOR, ai)
        pen = QPen(col, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        cx = dr.center().x()
        cy = dr.center().y()
        s = 5.0
        painter.drawLine(int(cx - s), int(cy), int(cx + s), int(cy))
        painter.drawLine(int(cx), int(cy - s), int(cx), int(cy + s))

    # ------------------------------------------------------------------ #
    #  Ввод                                                               #
    # ------------------------------------------------------------------ #
    def on_click(self, x: float, y: float) -> str | None:
        if self._plus_rect is not None and self._plus_rect.contains(x, y):
            self._plus_pressed = True
            QTimer.singleShot(120, self._release_plus)
            return "__plus__"
        if self._scrollbar_rect is not None and self._scrollbar_rect.contains(x, y):
            self._scrollbar_drag = True
            self.on_scrollbar_drag(y)
            return None
        for idx, row in self._row_rects:
            if row.contains(x, y):
                if 0 <= idx < len(self._names):
                    return self._names[idx]
        return None

    def _release_plus(self) -> None:
        self._plus_pressed = False
        if self._owner is not None:
            self._owner.update()

    def on_hover(self, x: float, y: float) -> None:
        new = -1
        for idx, row in self._row_rects:
            if row.contains(x, y):
                new = idx
                break
        if new != self._hover_index:
            self._hover_index = new
            if self._owner is not None:
                self._owner.update()

    def is_plus_rect(self, x: float, y: float) -> bool:
        return self._plus_rect is not None and self._plus_rect.contains(x, y)