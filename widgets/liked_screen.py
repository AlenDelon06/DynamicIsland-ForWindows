"""
Экран «Мне нравится»: список треков с миниатюрной обложкой,
названием и артистом. Поддерживает плавную прокрутку колесом,
drag скроллбара и кнопку «Обновить» (перезагрузить из сети).
"""

import os

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QPixmap
)

from .base import IslandWidget
from .text_utils import ellipsize
import config
import render


class LikedScreen(IslandWidget):
    name = "liked"

    def __init__(self):
        super().__init__()
        self._owner = None
        self._cover_loader = None
        self._tracks: list[dict] = []
        self._row_rects: list[tuple[int, QRectF]] = []
        self._hover_index = -1

        self._scroll_offset = 0
        self._max_scroll = 0
        self._scrollbar_rect: QRectF | None = None
        self._scrollbar_drag = False

        self._cover_cache: dict[str, QPixmap] = {}
        self._cover_pending: set[str] = set()

        self._refresh_rect: QRectF | None = None
        self._refreshing = False

        self._title_font = QFont(
            config.CLOCK_FONT_FAMILY, 11, QFont.Weight.DemiBold,
        )
        self._artist_font = QFont(
            config.CLOCK_FONT_FAMILY, 9, QFont.Weight.Normal,
        )
        self._header_font = QFont(
            config.CLOCK_FONT_FAMILY, 10, QFont.Weight.Normal,
        )

    def set_owner(self, owner) -> None:
        self._owner = owner

    def set_cover_loader(self, loader) -> None:
        self._cover_loader = loader

    def set_tracks(self, tracks: list[dict]) -> None:
        self._tracks = tracks
        self._hover_index = -1
        self._scroll_offset = 0
        self._cover_cache.clear()
        self._cover_pending.clear()
        self._refreshing = False
        if self._owner is not None:
            self._owner.update()

    def set_refreshing(self, on: bool) -> None:
        self._refreshing = on
        if self._owner is not None:
            self._owner.update()

    def get_tracks(self) -> list[dict]:
        return list(self._tracks)

    # ------------------------------------------------------------------ #
    #  Прокрутка (в пикселях)                                            #
    # ------------------------------------------------------------------ #
    def on_scroll(self, delta: int) -> None:
        if self._max_scroll <= 0:
            return
        row_h = config.LIKED_ROW_HEIGHT
        self._scroll_offset -= delta * row_h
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
    def _request_cover(self, track: dict) -> QPixmap | None:
        tid = track.get("id")
        if not tid:
            return None
        if tid in self._cover_cache:
            return self._cover_cache[tid]
        if tid in self._cover_pending:
            return None

        path = track.get("cover_path")
        if path and os.path.exists(path):
            pm = QPixmap(path)
            if not pm.isNull():
                self._cover_cache[tid] = pm
                return pm

        url = track.get("cover_url")
        if url and self._cover_loader is not None:
            self._cover_pending.add(tid)

            def on_loaded(pixmap, _tid=tid, _url=url):
                self._cover_pending.discard(_tid)
                if pixmap is not None and not pixmap.isNull():
                    self._cover_cache[_tid] = pixmap
                    if self._owner is not None:
                        self._owner.update()

            self._cover_loader.load(url, on_loaded)
        return None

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

        ai = int(a * 255)

        painter.save()
        painter.setClipPath(render.build_path(rect),
                            Qt.ClipOperation.IntersectClip)

        painter.setFont(self._header_font)
        painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
        header_y = rect.top() + 34
        painter.drawText(
            QRectF(rect.left() + 16, header_y, rect.width() - 80, 16),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Мне нравится",
        )

        # кнопка «Обновить» справа сверху (рядом с back, который рисует island)
        refresh_size = 24
        refresh_x = rect.right() - 16 - refresh_size
        refresh_y = rect.top() + 30
        self._refresh_rect = QRectF(refresh_x, refresh_y,
                                    refresh_size, refresh_size)
        self._draw_refresh(painter, self._refresh_rect, a)

        if not self._tracks:
            painter.setFont(self._artist_font)
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
            text = "Загрузка…" if self._refreshing else "Пусто"
            painter.drawText(
                QRectF(rect.left() + 16, header_y + 30,
                       rect.width() - 32, 30),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )
            painter.restore()
            return

        row_h = config.LIKED_ROW_HEIGHT
        top = header_y + 26
        visible_h = rect.bottom() - top - 8
        total_h = len(self._tracks) * row_h

        self._max_scroll = max(0, int(total_h - visible_h))
        self._scroll_offset = max(0, min(self._max_scroll, self._scroll_offset))

        offset = self._scroll_offset
        start_index = max(0, int(offset // row_h))
        intra = offset - start_index * row_h

        self._row_rects = []
        idx = start_index
        while idx < len(self._tracks):
            row_y = top + (idx - start_index) * row_h - intra
            if row_y + row_h <= top:
                idx += 1
                continue
            if row_y >= rect.bottom():
                break

            row_rect = QRectF(rect.left() + 8, row_y,
                              rect.width() - 24, row_h)
            self._row_rects.append((idx, row_rect))

            tr = self._tracks[idx]

            if idx == self._hover_index:
                hb = config.SEARCH_RESULT_HOVER_BG
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(QColor(hb[0], hb[1], hb[2],
                                              int(ai * 0.6))))
                painter.drawRoundedRect(row_rect.adjusted(2, 1, -2, -1), 6, 6)

            cover_size = config.LIKED_COVER_SIZE
            cover_x = row_rect.left() + 4
            cover_y = row_y + (row_h - cover_size) / 2
            cover_rect = QRectF(cover_x, cover_y, cover_size, cover_size)
            self._draw_cover(painter, cover_rect, tr, a)

            text_x = cover_rect.right() + 8
            text_w = row_rect.right() - text_x - 4

            painter.setFont(self._title_font)
            fm_t = painter.fontMetrics()
            title = ellipsize(tr["title"], fm_t, text_w)
            ty = row_y + row_h / 2 - 2
            painter.setPen(QColor(*config.WEATHER_APP_TEXT, ai))
            painter.drawText(
                QRectF(text_x, ty - fm_t.ascent(), text_w, fm_t.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom,
                title,
            )

            painter.setFont(self._artist_font)
            fm_a = painter.fontMetrics()
            artist = ellipsize(tr["artist"], fm_a, text_w)
            ay = row_y + row_h / 2 + 2
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
            painter.drawText(
                QRectF(text_x, ay, text_w, fm_a.height()),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                artist,
            )

            idx += 1

        # полоса прокрутки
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

        painter.restore()

    def _draw_refresh(self, painter: QPainter, r: QRectF,
                      alpha: float) -> None:
        ai = int(alpha * 255)
        bg = config.MENU_BUTTON_BG

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                      int(bg[3] * alpha))))
        painter.drawEllipse(r)

        col = QColor(*config.MENU_BUTTON_COLOR, ai)
        pen = QPen(col, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        cx = r.center().x()
        cy = r.center().y()
        radius = r.width() * 0.28

        # дуга «обновления» с разрывом
        painter.drawArc(
            QRectF(cx - radius, cy - radius, radius * 2, radius * 2),
            int(40 * 16), int(280 * 16),
        )

        # стрелка на конце дуги
        import math
        ang = math.radians(40)
        ex = cx + radius * math.cos(ang)
        ey = cy - radius * math.sin(ang)
        s = 3.2
        painter.drawLine(int(ex), int(ey), int(ex - s), int(ey - s * 0.3))
        painter.drawLine(int(ex), int(ey), int(ex - s * 0.2), int(ey + s))

    # ------------------------------------------------------------------ #
    def _draw_cover(self, painter: QPainter, r: QRectF, track: dict,
                    a: float) -> None:
        ai = int(a * 255)

        pm = self._request_cover(track)
        if pm is not None and not pm.isNull():
            path = QPainterPath()
            path.addRoundedRect(r, 4, 4)
            painter.save()
            painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,
                                  True)
            side = min(pm.width(), pm.height())
            src = QRectF(
                (pm.width() - side) / 2.0,
                (pm.height() - side) / 2.0,
                side, side,
            )
            painter.setOpacity(a)
            painter.drawPixmap(r, pm, src)
            painter.restore()
            return

        bg = config.APP_MEDIA_BG
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2], int(ai * 0.9))))
        painter.drawRoundedRect(r, 4, 4)

        painter.setFont(QFont(config.CLOCK_FONT_FAMILY,
                              int(r.height() * 0.4), QFont.Weight.Bold))
        painter.setPen(QColor(255, 255, 255, ai))
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, "♪")

    # ------------------------------------------------------------------ #
    def on_click(self, x: float, y: float) -> str | tuple | dict | None:
        if self._refresh_rect is not None and self._refresh_rect.contains(x, y):
            return "__refresh__"
        if self._scrollbar_rect is not None \
                and self._scrollbar_rect.contains(x, y):
            self._scrollbar_drag = True
            self.on_scrollbar_drag(y)
            return None
        for idx, row in self._row_rects:
            if row.contains(x, y):
                if 0 <= idx < len(self._tracks):
                    return self._tracks[idx]
        return None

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