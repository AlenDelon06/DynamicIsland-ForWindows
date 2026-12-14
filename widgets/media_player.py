"""
Медиаплеер. iOS-стиль: squircle-обложка с переворотом,
размытая обложка за обложкой, «дыхание» при басе,
тонкий прогресс с перемоткой, круглые кнопки,
кнопка-сердечко, press-отклик, play-pulse, stagger.
"""

import math
import time

from PyQt6.QtCore import QRectF, Qt, QPointF, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QPixmap,
    QRadialGradient, QLinearGradient
)

from .base import IslandWidget, qfont_weight
from .cover_flip import draw_flip_cover
from .text_utils import ellipsize
from .color_utils import dominant_color, boost, ensure_visible
import config


class MediaPlayer(IslandWidget):
    name = "media"

    def __init__(self):
        super().__init__()
        self._on_button = None
        self._on_seek = None
        self._owner = None

        self._title = "Название трека"
        self._artist = "Исполнитель"
        self._position = 0.0
        self._duration = 0.0
        self._is_playing = False
        self._current_track: dict | None = None

        self._cover: QPixmap | None = None
        self._cover_url: str | None = None
        self._prev_cover: QPixmap | None = None
        self._flip_progress = 1.0
        self._accent: tuple[int, int, int] = (180, 180, 190)

        # размытая обложка за обложкой
        self._bg_cover_current: QPixmap | None = None
        self._bg_cover_target: QPixmap | None = None
        self._bg_fade: float = 1.0

        # дыхание при басе
        self._breath_phase: float = 0.0
        self._breath_timer = QTimer()
        self._breath_timer.setInterval(config.ANIM_TICK_INTERVAL)
        self._breath_timer.timeout.connect(self._tick_breath)

        self._title_font = QFont(
            config.CLOCK_FONT_FAMILY, config.MEDIA_TITLE_FONT_SIZE,
            qfont_weight(config.MEDIA_TITLE_FONT_WEIGHT),
        )
        self._artist_font = QFont(
            config.CLOCK_FONT_FAMILY, config.MEDIA_ARTIST_FONT_SIZE,
            qfont_weight(config.MEDIA_ARTIST_FONT_WEIGHT),
        )
        self._time_font = QFont(
            config.CLOCK_FONT_FAMILY, config.MEDIA_TIME_FONT_SIZE,
            QFont.Weight.Normal,
        )

        self._button_rects: dict[str, QRectF] = {}
        self._bar_rect: QRectF | None = None
        self._heart_rect: QRectF | None = None
        self._cover_rect: QRectF | None = None
        self._dragging = False

        self._play_t0 = 0.0
        self._pulse_timer = QTimer()
        self._pulse_timer.setInterval(config.ANIM_TICK_INTERVAL)
        self._pulse_timer.timeout.connect(self._tick_pulse)

        self._flip_timer = QTimer()
        self._flip_timer.setInterval(config.COVER_FLIP_TICK_MS)
        self._flip_timer.timeout.connect(self._tick_flip)

    def set_on_button(self, callback):
        self._on_button = callback

    def set_on_seek(self, callback):
        self._on_seek = callback

    def set_owner(self, owner) -> None:
        self._owner = owner

    def accent(self) -> tuple[int, int, int]:
        return self._accent

    def get_track(self) -> dict | None:
        return self._current_track

    def set_current_track(self, track: dict | None) -> None:
        self._current_track = track

    def set_track(self, title: str, artist: str,
                  position_s: float = 0.0, duration_s: float = 0.0) -> None:
        self._title = title
        self._artist = artist
        self._position = position_s
        self._duration = duration_s
        self._dragging = False

    def set_playing(self, playing: bool) -> None:
        if playing and not self._is_playing:
            self._play_t0 = time.monotonic()
            self._pulse_timer.start()
            self._breath_timer.start()
        elif not playing:
            self._pulse_timer.stop()
            self._breath_timer.stop()
        self._is_playing = playing
        if self._owner is not None:
            self._owner.update()

    def set_position(self, position_s: float, duration_s: float) -> None:
        if self._dragging:
            self._duration = duration_s
            if self._owner is not None:
                self._owner.update()
            return
        self._position = position_s
        self._duration = duration_s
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
        self._prev_cover = self._cover
        self._cover = pixmap
        if url is not None:
            self._cover_url = url
        if pixmap is not None and not pixmap.isNull():
            self._accent = boost(ensure_visible(dominant_color(pixmap)), 1.15)
            self._bg_cover_current = self._bg_cover_target
            self._bg_cover_target = self._blur_pixmap(pixmap)
            self._bg_fade = 0.0
        self._start_flip()

    def clear_cover(self) -> None:
        if self._cover is None and self._cover_url is None:
            return
        self._prev_cover = self._cover
        self._cover = None
        self._cover_url = None
        self._accent = (180, 180, 190)
        self._bg_cover_current = self._bg_cover_target
        self._bg_cover_target = None
        self._bg_fade = 0.0
        self._start_flip()

    @staticmethod
    def _blur_pixmap(pm: QPixmap, factor: int = 8) -> QPixmap | None:
        """Простой blur: уменьшить → увеличить с SmoothTransformation."""
        if pm is None or pm.isNull():
            return None
        w = max(1, pm.width() // factor)
        h = max(1, pm.height() // factor)
        small = pm.scaled(
            w, h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        return small.scaled(
            pm.width(), pm.height(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

    def _start_flip(self) -> None:
        self._flip_progress = 0.0
        self._flip_timer.start()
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

    def _tick_pulse(self) -> None:
        if not self._is_playing:
            self._pulse_timer.stop()
            return
        if self._owner is None:
            return
        if getattr(self._owner, "_current_screen", "") != "media":
            return
        self._owner.update()

    def _tick_breath(self) -> None:
        if not self._is_playing:
            self._breath_timer.stop()
            return
        dt = config.ANIM_TICK_INTERVAL / 1000.0
        self._breath_phase = (self._breath_phase
                              + dt * (config.MEDIA_BREATH_BPM / 60.0)) % 1.0
        if self._owner is not None:
            self._owner.update()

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

        cover = config.MEDIA_COVER_SIZE
        gap = config.MEDIA_COVER_GAP
        top = rect.top() + config.MEDIA_TOP_PADDING
        left_pad = 48

        cover_x = rect.left() + left_pad
        cover_rect = QRectF(cover_x, top, cover, cover)
        self._cover_rect = cover_rect
        self._draw_cover(painter, cover_rect, a)

        text_x = cover_rect.right() + gap
        text_w = rect.right() - 18 - text_x

        t_text = self._stagger_local(content_progress, 1)
        t_bar = self._stagger_local(content_progress, 2)
        t_btn = self._stagger_local(content_progress, 3)

        if t_text > 0:
            slide = (1.0 - t_text) * config.STAGGER_SLIDE_PX
            painter.setFont(self._title_font)
            fm_t = painter.fontMetrics()
            title = ellipsize(self._title, fm_t, text_w - 30)
            ty = cover_rect.top() + fm_t.ascent() + 6 + slide
            tr, tg, tb = config.MEDIA_TITLE_COLOR
            painter.setPen(QColor(tr, tg, tb, int(ai * t_text)))
            painter.drawText(
                QRectF(text_x, ty - fm_t.ascent(), text_w - 30, fm_t.height()),
                Qt.AlignmentFlag.AlignLeft, title,
            )

            painter.setFont(self._artist_font)
            fm_a = painter.fontMetrics()
            artist = ellipsize(self._artist, fm_a, text_w - 30)
            ay = ty + fm_t.descent() + config.MEDIA_TITLE_ARTIST_GAP + fm_a.ascent()
            ar, ag, ab = config.MEDIA_ARTIST_COLOR
            painter.setPen(QColor(ar, ag, ab, int(ai * t_text)))
            painter.drawText(
                QRectF(text_x, ay - fm_a.ascent(), text_w - 30, fm_a.height()),
                Qt.AlignmentFlag.AlignLeft, artist,
            )

        heart_size = 20
        heart_x = rect.right() - 18 - heart_size
        heart_y = rect.top() + 10
        self._heart_rect = QRectF(heart_x, heart_y, heart_size, heart_size)
        self._draw_heart(painter, self._heart_rect, a)

        bar_y = cover_rect.bottom() + 12
        bar_x = rect.left() + left_pad
        bar_w = rect.width() - 2 * left_pad
        if t_bar > 0:
            self._draw_progress(painter, bar_x, bar_y, bar_w, a * t_bar)

        if t_btn > 0:
            self._draw_buttons(
                painter, rect,
                bar_y + config.MEDIA_BAR_HEIGHT + config.MEDIA_TIME_FONT_SIZE + 14,
                a * t_btn,
            )

    def _draw_heart(self, painter, r: QRectF, alpha: float) -> None:
        ai = int(alpha * 255)
        cx = r.center().x()
        cy = r.center().y()
        s = r.width() * 0.45

        path = QPainterPath()
        path.moveTo(cx, cy + s * 0.8)
        path.cubicTo(cx - s * 1.4, cy - s * 0.2,
                     cx - s * 0.8, cy - s * 1.0,
                     cx, cy - s * 0.4)
        path.cubicTo(cx + s * 0.8, cy - s * 1.0,
                     cx + s * 1.4, cy - s * 0.2,
                     cx, cy + s * 0.8)
        path.closeSubpath()

        painter.setPen(QPen(QColor(*config.LIKED_HEART_COLOR, ai), 1.6))
        painter.setBrush(QBrush(QColor(*config.LIKED_HEART_COLOR, ai)))
        painter.drawPath(path)

    @staticmethod
    def _stagger_local(cp: float, index: int) -> float:
        if cp >= 1.0:
            return 1.0
        start = min(0.6, index * 0.10)
        span = 0.4
        return max(0.0, min(1.0, (cp - start) / span))

    # ------------------------------------------------------------------ #
    def _draw_cover(self, painter: QPainter, r: QRectF, alpha: float) -> None:
        # 19: размытая обложка за обложкой (cross-fade)
        self._draw_bg_cover(painter, r, alpha)

        # 8: дыхание при басе
        if self._is_playing and config.MEDIA_BREATH_SCALE > 0:
            breath = math.sin(self._breath_phase * 2.0 * math.pi)
            scale = 1.0 + config.MEDIA_BREATH_SCALE * breath
            if abs(scale - 1.0) > 0.0005:
                c = r.center()
                w = r.width() * scale
                h = r.height() * scale
                r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

        # свечение вокруг обложки
        if self._is_playing and int(alpha * 255) > 0:
            glow = QRadialGradient(r.center(), r.width() * 1.0)
            ar, ag, ab = self._accent
            glow.setColorAt(0.0, QColor(ar, ag, ab, int(80 * alpha)))
            glow.setColorAt(0.55, QColor(ar, ag, ab, int(40 * alpha)))
            glow.setColorAt(1.0, QColor(ar, ag, ab, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(glow))
            painter.drawEllipse(r.adjusted(-12, -12, 12, 12))

        path = QPainterPath()
        path.addRoundedRect(r, config.MEDIA_COVER_RADIUS,
                            config.MEDIA_COVER_RADIUS)

        draw_flip_cover(
            painter, r, alpha,
            self._cover, self._prev_cover, self._flip_progress,
            config.MEDIA_COVER_RADIUS,
            fallback_font_scale=0.5,
            border_alpha=int(alpha * 20),
        )

        # блик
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

    def _draw_bg_cover(self, painter: QPainter, r: QRectF,
                       alpha: float) -> None:
        """Размытая обложка за squircle, cross-fade между текущей и целевой."""
        pad = config.MEDIA_BG_COVER_PAD
        bg_rect = r.adjusted(-pad, -pad, pad, pad)

        if self._bg_fade < 1.0:
            self._bg_fade = min(1.0, self._bg_fade + config.MEDIA_BG_COVER_LERP)
            if self._bg_fade >= 1.0:
                self._bg_cover_current = self._bg_cover_target
                self._bg_cover_target = None

        if self._bg_cover_current is not None and not self._bg_cover_current.isNull():
            a1 = int(config.MEDIA_BG_COVER_BLUR_ALPHA
                     * (1.0 - self._bg_fade) * alpha)
            if a1 > 0:
                path = QPainterPath()
                path.addRoundedRect(bg_rect, config.MEDIA_COVER_RADIUS + pad,
                                    config.MEDIA_COVER_RADIUS + pad)
                painter.save()
                painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
                painter.setOpacity(a1 / 255.0)
                src = QRectF(self._bg_cover_current.rect())
                painter.drawPixmap(bg_rect, self._bg_cover_current, src)
                painter.restore()

        if self._bg_cover_target is not None and not self._bg_cover_target.isNull():
            a2 = int(config.MEDIA_BG_COVER_BLUR_ALPHA
                     * self._bg_fade * alpha)
            if a2 > 0:
                path = QPainterPath()
                path.addRoundedRect(bg_rect, config.MEDIA_COVER_RADIUS + pad,
                                    config.MEDIA_COVER_RADIUS + pad)
                painter.save()
                painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
                painter.setOpacity(a2 / 255.0)
                src = QRectF(self._bg_cover_target.rect())
                painter.drawPixmap(bg_rect, self._bg_cover_target, src)
                painter.restore()

    # ------------------------------------------------------------------ #
    def _draw_progress(self, painter: QPainter, x: float, y: float,
                       w: float, alpha: float) -> None:
        h = config.MEDIA_BAR_HEIGHT
        r = config.MEDIA_BAR_RADIUS
        ai = int(alpha * 255)

        bg = config.MEDIA_BAR_BG_COLOR
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                      int(bg[3] * alpha))))
        painter.drawRoundedRect(QRectF(x, y, w, h), r, r)

        frac = 0.0
        if self._duration > 0:
            frac = max(0.0, min(1.0, self._position / self._duration))
        fw = w * frac
        if fw > 0.5:
            ar, ag, ab = self._accent
            painter.setBrush(QBrush(QColor(ar, ag, ab, ai)))
            painter.drawRoundedRect(QRectF(x, y, fw, h), r, r)

        self._bar_rect = QRectF(x, y - 4, w, h + 8)

        painter.setFont(self._time_font)
        fm = painter.fontMetrics()
        t_left = self._fmt_time(self._position)
        t_right = self._fmt_time(self._duration)
        ty = y + h + config.MEDIA_BAR_TIME_GAP + fm.ascent()

        tc = config.MEDIA_TIME_COLOR
        painter.setPen(QColor(tc[0], tc[1], tc[2], ai))
        painter.drawText(QRectF(x, ty - fm.ascent(), w / 2, fm.height()),
                         Qt.AlignmentFlag.AlignLeft, t_left)
        tw = fm.horizontalAdvance(t_right)
        painter.drawText(QRectF(x + w - tw, ty - fm.ascent(),
                                tw, fm.height()),
                         Qt.AlignmentFlag.AlignLeft, t_right)

    # ------------------------------------------------------------------ #
    def _draw_buttons(self, painter: QPainter, rect: QRectF,
                      y: float, alpha: float) -> None:
        buttons = ["prev", "play", "next", "wave", "search"]
        size = config.MEDIA_BUTTON_SIZE
        gap = config.MEDIA_BUTTON_GAP
        total_w = len(buttons) * size + (len(buttons) - 1) * gap
        start_x = rect.left() + (rect.width() - total_w) / 2.0

        self._button_rects = {}
        for i, btn in enumerate(buttons):
            bx = start_x + i * (size + gap)
            br = QRectF(bx, y, size, size)
            self._button_rects[btn] = br
            self._draw_button(painter, br, btn, alpha)

    def _draw_button(self, painter: QPainter, r: QRectF,
                     btn: str, alpha: float) -> None:
        if btn == "play" and self._is_playing:
            elapsed = (time.monotonic() - self._play_t0) * 1000.0
            phase = (elapsed % config.PLAY_PULSE_PERIOD_MS) / config.PLAY_PULSE_PERIOD_MS
            wave = 0.5 - 0.5 * math.cos(phase * 2.0 * math.pi)
            scale = 1.0 + (config.PLAY_PULSE_SCALE - 1.0) * wave
            c = r.center()
            w = r.width() * scale
            h = r.height() * scale
            r = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

        bg = config.MEDIA_BUTTON_BG
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                      int(bg[3] * alpha))))
        painter.drawEllipse(r)

        c = config.MEDIA_BUTTON_COLOR
        col = QColor(c[0], c[1], c[2], int(alpha * 255))
        painter.setPen(QPen(col, 1.8))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        cx = r.center().x()
        cy = r.center().y()
        s = r.width() * 0.20

        if btn == "prev":
            painter.drawLine(int(cx + s * 0.4), int(cy - s),
                             int(cx + s * 0.4), int(cy + s))
            path = QPainterPath()
            path.moveTo(cx + s * 0.4, cy)
            path.lineTo(cx - s * 0.6, cy - s)
            path.lineTo(cx - s * 0.6, cy + s)
            path.closeSubpath()
            painter.drawPath(path)
        elif btn == "next":
            painter.drawLine(int(cx - s * 0.4), int(cy - s),
                             int(cx - s * 0.4), int(cy + s))
            path = QPainterPath()
            path.moveTo(cx - s * 0.4, cy)
            path.lineTo(cx + s * 0.6, cy - s)
            path.lineTo(cx + s * 0.6, cy + s)
            path.closeSubpath()
            painter.drawPath(path)
        elif btn == "play":
            if self._is_playing:
                painter.drawLine(int(cx - s * 0.35), int(cy - s),
                                 int(cx - s * 0.35), int(cy + s))
                painter.drawLine(int(cx + s * 0.35), int(cy - s),
                                 int(cx + s * 0.35), int(cy + s))
            else:
                path = QPainterPath()
                path.moveTo(cx - s * 0.5, cy - s)
                path.lineTo(cx + s, cy)
                path.lineTo(cx - s * 0.5, cy + s)
                path.closeSubpath()
                painter.drawPath(path)
        elif btn == "wave":
            for dy in (-s * 0.6, 0.0, s * 0.6):
                path = QPainterPath()
                path.moveTo(cx - s * 0.8, cy + dy)
                path.cubicTo(cx - s * 0.3, cy + dy - s * 0.5,
                             cx + s * 0.3, cy + dy + s * 0.5,
                             cx + s * 0.8, cy + dy)
                painter.drawPath(path)
        elif btn == "search":
            painter.drawEllipse(QPointF(cx - s * 0.2, cy - s * 0.2),
                                s * 0.7, s * 0.7)
            painter.drawLine(int(cx + s * 0.3), int(cy + s * 0.3),
                             int(cx + s * 0.9), int(cy + s * 0.9))

    # ------------------------------------------------------------------ #
    def _seek_from_x(self, x: float) -> float | None:
        if self._bar_rect is None or self._duration <= 0:
            return None
        bw = self._bar_rect.width()
        if bw <= 0:
            return None
        frac = (x - self._bar_rect.left()) / bw
        frac = max(0.0, min(1.0, frac))
        return frac * self._duration

    def on_click(self, x: float, y: float) -> str | None:
        if self._heart_rect is not None and self._heart_rect.contains(x, y):
            return "like"
        if self._cover_rect is not None and self._cover_rect.contains(x, y):
            return "open_now_playing"
        if self._bar_rect is not None and self._bar_rect.contains(x, y):
            if self._duration <= 0:
                return "__seek__"
            self._dragging = True
            sec = self._seek_from_x(x)
            if sec is not None:
                self._position = sec
                if self._on_seek is not None:
                    self._on_seek(sec)
            return "__seek__"
        for name, r in self._button_rects.items():
            if r.contains(x, y):
                return name
        return None

    def on_drag(self, x: float) -> None:
        if not self._dragging:
            return
        sec = self._seek_from_x(x)
        if sec is not None:
            self._position = sec
            if self._on_seek is not None:
                self._on_seek(sec)
            if self._owner is not None:
                self._owner.update()

    def on_release(self) -> None:
        if not self._dragging:
            return
        self._dragging = False
        if self._on_seek is not None:
            self._on_seek(self._position)

    def is_dragging(self) -> bool:
        return self._dragging

    # ------------------------------------------------------------------ #
    @staticmethod
    def _fmt_time(sec: float) -> str:
        sec = max(0, int(sec))
        m, s = divmod(sec, 60)
        return f"{m:02d}:{s:02d}"