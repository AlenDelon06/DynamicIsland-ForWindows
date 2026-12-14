"""
Экран «Сейчас играет»: обложка слева, текст песни справа
(5 строк, центральная — текущая), кнопка волны, скролл, клик по строке.
Кнопку «назад» рисует island.
"""

import re
from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QPixmap
)

from .base import IslandWidget
from .color_utils import dominant_color, boost, ensure_visible
from .text_utils import ellipsize
import config


_LRC_RE = re.compile(r"\[(\d+):(\d+)(?:\.(\d+))?\]\s*(.*)")


class NowPlaying(IslandWidget):
    name = "now_playing"

    def __init__(self):
        super().__init__()
        self._owner = None
        self._track: dict | None = None
        self._cover: QPixmap | None = None
        self._bg_cover: QPixmap | None = None
        self._accent: tuple[int, int, int] = (180, 180, 190)

        self._lines: list[tuple[float | None, str]] = []
        self._lyrics_loading = False
        self._has_lyrics = False

        self._position = 0.0
        self._duration = 0.0

        self._manual_scroll = 0.0
        self._auto_center_timer = QTimer()
        self._auto_center_timer.setSingleShot(True)
        self._auto_center_timer.setInterval(3000)
        self._auto_center_timer.timeout.connect(self._auto_center_tick)

        self._title_font = QFont(
            config.CLOCK_FONT_FAMILY, 14, QFont.Weight.Bold,
        )
        self._artist_font = QFont(
            config.CLOCK_FONT_FAMILY, 10, QFont.Weight.Normal,
        )
        self._line_font_center = QFont(
            config.CLOCK_FONT_FAMILY, 12, QFont.Weight.DemiBold,
        )
        self._line_font_side = QFont(
            config.CLOCK_FONT_FAMILY, 9, QFont.Weight.Normal,
        )
        self._small_font = QFont(
            config.CLOCK_FONT_FAMILY, 10, QFont.Weight.Normal,
        )

        self._wave_rect: QRectF | None = None
        self._line_rects: list[tuple[int, QRectF]] = []
        self._text_area = QRectF()

    def set_owner(self, owner) -> None:
        self._owner = owner

    def accent(self) -> tuple[int, int, int]:
        return self._accent

    # ------------------------------------------------------------------ #
    def set_track(self, track: dict | None) -> None:
        if track is None:
            return
        self._track = track
        self._cover = None
        self._bg_cover = None
        self._lines = []
        self._has_lyrics = False
        self._lyrics_loading = False
        self._manual_scroll = 0.0
        self._position = 0.0

    def set_cover(self, pixmap: QPixmap | None) -> None:
        if pixmap is None or pixmap.isNull():
            return
        self._cover = pixmap
        self._bg_cover = pixmap.scaled(
            8, 8,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self._accent = boost(ensure_visible(dominant_color(pixmap)), 1.15)
        if self._owner is not None:
            self._owner.update()

    def set_position(self, position_s: float, duration_s: float) -> None:
        self._position = max(0.0, position_s)
        self._duration = max(0.0, duration_s)
        if self._owner is not None:
            self._owner.update()

    def set_loading(self) -> None:
        self._lyrics_loading = True
        self._lines = []
        self._has_lyrics = False
        if self._owner is not None:
            self._owner.update()

    def set_lyrics(self, text: str | None) -> None:
        self._lyrics_loading = False
        self._lines = []
        self._has_lyrics = False
        if not text:
            if self._owner is not None:
                self._owner.update()
            return

        parsed: list[tuple[float | None, str]] = []
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                continue
            m = _LRC_RE.match(line)
            if m:
                mm = int(m.group(1))
                ss = int(m.group(2))
                frac = m.group(3) or "0"
                frac_val = int(frac) / (10 ** len(frac))
                t = mm * 60 + ss + frac_val
                content = m.group(4).strip()
                if content:
                    parsed.append((t, content))
            else:
                parsed.append((None, line))

        if not parsed:
            if self._owner is not None:
                self._owner.update()
            return

        has_timings = any(t is not None for t, _ in parsed)
        if has_timings:
            parsed.sort(key=lambda x: (x[0] if x[0] is not None else 0.0))
        self._lines = parsed
        self._has_lyrics = True

        if self._owner is not None:
            self._owner.update()

    # ------------------------------------------------------------------ #
    def _current_line_index(self) -> int:
        if not self._lines:
            return 0
        if self._lines[0][0] is not None:
            idx = 0
            for i, (t, _) in enumerate(self._lines):
                if t is None:
                    continue
                if t <= self._position + 0.05:
                    idx = i
                else:
                    break
            return idx
        if self._duration <= 0:
            return 0
        frac = max(0.0, min(1.0, self._position / self._duration))
        return min(len(self._lines) - 1, int(frac * len(self._lines)))

    def _line_time(self, idx: int) -> float | None:
        if not self._lines or idx < 0 or idx >= len(self._lines):
            return None
        t = self._lines[idx][0]
        if t is not None:
            return t
        if self._duration <= 0:
            return None
        return self._duration * idx / max(1, len(self._lines))

    def _auto_center_tick(self) -> None:
        if abs(self._manual_scroll) < 0.05:
            self._manual_scroll = 0.0
            return
        self._manual_scroll *= 0.7
        if self._owner is not None:
            self._owner.update()
        self._auto_center_timer.start(80)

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
        pad = 18

        if self._bg_cover is not None and not self._bg_cover.isNull():
            painter.save()
            path = QPainterPath()
            path.addRoundedRect(rect, config.CORNER_RADIUS, config.CORNER_RADIUS)
            painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
            painter.setOpacity(0.35 * a)
            src = QRectF(self._bg_cover.rect())
            painter.drawPixmap(rect, self._bg_cover, src)
            painter.restore()

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, int(120 * a)))
        painter.drawRoundedRect(rect, config.CORNER_RADIUS, config.CORNER_RADIUS)

        self._wave_rect = QRectF(rect.right() - 42, rect.top() + 14, 28, 28)
        bg = config.MENU_BUTTON_BG
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2], int(bg[3] * a))))
        painter.drawEllipse(self._wave_rect)
        c = config.MEDIA_BUTTON_COLOR
        painter.setPen(QPen(QColor(c[0], c[1], c[2], int(255 * a)), 1.6))
        wc = self._wave_rect.center()
        s = 5.0
        for dy in (-s * 0.6, 0.0, s * 0.6):
            path = QPainterPath()
            path.moveTo(wc.x() - s * 0.8, wc.y() + dy)
            path.cubicTo(wc.x() - s * 0.3, wc.y() + dy - s * 0.5,
                         wc.x() + s * 0.3, wc.y() + dy + s * 0.5,
                         wc.x() + s * 0.8, wc.y() + dy)
            painter.drawPath(path)

        if self._track is None:
            return

        cover_size = 140
        cover_x = rect.left() + pad
        body_top = rect.top() + 56
        body_bottom = rect.bottom() - pad
        cover_y = body_top + (body_bottom - body_top - cover_size) / 2.0
        cover_rect = QRectF(cover_x, cover_y, cover_size, cover_size)

        if self._cover is not None and not self._cover.isNull():
            path = QPainterPath()
            path.addRoundedRect(cover_rect, 14, 14)
            painter.save()
            painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
            side = min(self._cover.width(), self._cover.height())
            src = QRectF(
                (self._cover.width() - side) / 2.0,
                (self._cover.height() - side) / 2.0,
                side, side,
            )
            painter.setOpacity(a)
            painter.drawPixmap(cover_rect, self._cover, src)
            painter.restore()
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(*config.APP_MEDIA_BG, int(ai * 0.9)))
            painter.drawRoundedRect(cover_rect, 14, 14)
            painter.setFont(QFont(config.CLOCK_FONT_FAMILY, 48,
                                  QFont.Weight.Bold))
            painter.setPen(QColor(255, 255, 255, ai))
            painter.drawText(cover_rect, Qt.AlignmentFlag.AlignCenter, "♪")

        title = self._track.get("title", "")
        artist = self._track.get("artist", "")

        painter.setFont(self._title_font)
        fm_t = painter.fontMetrics()
        title = ellipsize(title, fm_t, cover_size)
        ty = cover_rect.bottom() + 12 + fm_t.ascent()
        painter.setPen(QColor(255, 255, 255, ai))
        painter.drawText(
            QRectF(cover_x, ty - fm_t.ascent(), cover_size, fm_t.height()),
            Qt.AlignmentFlag.AlignLeft, title,
        )

        painter.setFont(self._artist_font)
        fm_a = painter.fontMetrics()
        artist = ellipsize(artist, fm_a, cover_size)
        ay = ty + fm_t.descent() + 4 + fm_a.ascent()
        painter.setPen(QColor(*config.MEDIA_ARTIST_COLOR, ai))
        painter.drawText(
            QRectF(cover_x, ay - fm_a.ascent(), cover_size, fm_a.height()),
            Qt.AlignmentFlag.AlignLeft, artist,
        )

        text_x = cover_rect.right() + 16
        text_w = rect.right() - pad - text_x
        text_top = body_top
        text_bottom = body_bottom
        self._text_area = QRectF(text_x, text_top, text_w, text_bottom - text_top)

        if self._lyrics_loading:
            painter.setFont(self._small_font)
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
            painter.drawText(self._text_area,
                             Qt.AlignmentFlag.AlignCenter,
                             "Загрузка текста…")
            return

        if not self._has_lyrics or not self._lines:
            painter.setFont(self._small_font)
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
            painter.drawText(self._text_area,
                             Qt.AlignmentFlag.AlignCenter,
                             "Текст недоступен")
            return

        center_idx = self._current_line_index()
        center_idx += int(round(self._manual_scroll))
        center_idx = max(0, min(len(self._lines) - 1, center_idx))

        line_spacing = (self._line_font_center.pointSize() + 6) * 2
        center_y = self._text_area.center().y()

        painter.save()
        painter.setClipRect(self._text_area)

        self._line_rects = []
        for offset in range(-2, 3):
            idx = center_idx + offset
            if idx < 0 or idx >= len(self._lines):
                continue
            text = self._lines[idx][1]
            is_center = (offset == 0)

            if is_center:
                painter.setFont(self._line_font_center)
                col = QColor(255, 255, 255, ai)
            else:
                painter.setFont(self._line_font_side)
                dist = abs(offset)
                alpha_mult = 1.0 if dist == 1 else 0.6
                col = QColor(255, 255, 255,
                             int(ai * 0.55 * alpha_mult))

            fm = painter.fontMetrics()
            line_h = fm.height()
            y = center_y + offset * line_spacing - line_h / 2.0
            line_rect = QRectF(text_x, y, text_w, line_h)

            line_text = ellipsize(text, fm, text_w)

            self._line_rects.append((idx, line_rect))

            painter.setPen(col)
            painter.drawText(
                QRectF(text_x, y, text_w, line_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                line_text,
            )

        painter.restore()

    # ------------------------------------------------------------------ #
    def on_click(self, x: float, y: float) -> str | tuple | None:
        if self._wave_rect is not None and self._wave_rect.contains(x, y):
            return "__wave__"
        for idx, r in self._line_rects:
            if r.contains(x, y):
                t = self._line_time(idx)
                if t is not None:
                    return ("__seek_line__", t)
        return None

    def on_scroll(self, delta: int) -> None:
        if not self._has_lyrics:
            return
        self._manual_scroll -= delta * 0.5
        max_off = 10
        self._manual_scroll = max(-max_off, min(max_off, self._manual_scroll))
        self._auto_center_timer.start()
        if self._owner is not None:
            self._owner.update()