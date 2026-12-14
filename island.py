"""
Класс DynamicIsland — окно острова и оркестратор виджетов.
"""

import math
import os
import random
import threading
import time

from PyQt6.QtWidgets import QApplication, QWidget
from PyQt6.QtCore import (
    Qt, QRectF, QPropertyAnimation, QEasingCurve,
    QTimer, pyqtProperty
)
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QConicalGradient
)

import config
import render
import app_manager
from cover_loader import CoverLoader
from weather_service import WeatherService
from bass_analyzer import BassAnalyzer
from bass_adapter import BassAdapter
from widgets.notification import Notification
from widgets.app_menu import AppMenu
from widgets.media_player import MediaPlayer
from widgets.search_screen import SearchScreen
from widgets.eq_bars import EqBars
from widgets.weather import WeatherWidget
from widgets.weather_app import WeatherApp
from widgets.liked_screen import LikedScreen
from widgets.now_playing import NowPlaying
from widgets.app1_launcher import App1Launcher
from widgets.expanded_panel import ExpandedPanel, LAMP_COLORS
from widgets.lamp_control import LampController
from media_service import MediaService
from download_manager import DownloadManager

try:
    import vlc
    _VLC_OK = True
except ImportError:
    _VLC_OK = False


SEEK_THROTTLE_MS = 80
PLAY_RETRY_DELAY_MS = 500
PLAY_RETRY_MAX = 3


class DynamicIsland(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, True)
        self.setAcceptDrops(True)

        win_w = max(config.EXPANDED_WIDTH, config.WEATHER_APP_WIDTH)
        win_h = max(config.EXPANDED_HEIGHT, config.WEATHER_APP_HEIGHT,
                    config.LIKED_APP_HEIGHT, config.NOW_PLAYING_HEIGHT,
                    config.APP1_HEIGHT)
        screen_geo = QApplication.primaryScreen().geometry()
        win_x = screen_geo.x() + (screen_geo.width() - win_w) // 2
        win_y = screen_geo.y() + config.TOP_OFFSET
        self.setGeometry(win_x, win_y, win_w, win_h)

        self._progress = 0.0
        self._is_expanded = False
        self._widgets: list = []
        self._current_screen = "panel"

        self._target_height = float(config.EXPANDED_HEIGHT)
        self._height_anim = QPropertyAnimation(self, b"target_height")

        self._spring_velocity = 0.0
        self._spring_target = 0.0
        self._spring_timer = QTimer(self)
        self._spring_timer.setInterval(config.SPRING_TICK_INTERVAL)
        self._spring_timer.timeout.connect(self._spring_step)

        self._hover_progress = 0.0
        self._hover_animation = QPropertyAnimation(self, b"hover_progress")
        self._hover_animation.setDuration(config.HOVER_ANIMATION_DURATION)
        self._hover_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._content_progress = 1.0
        self._content_animation = QPropertyAnimation(self, b"content_progress")
        self._content_animation.setDuration(config.STAGGER_DURATION_MS
                                            + config.STAGGER_DELAY_MS * 5)
        self._content_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._pressed_owner = None
        self._pressed_name: str | None = None
        self._press_progress = 0.0
        self._press_animation = QPropertyAnimation(self, b"press_progress")
        self._press_animation.setDuration(config.PRESS_DURATION_MS)
        self._press_animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._notification = Notification()
        self._notification_active = False
        self._was_expanded_before_notification = False
        self._notification_progress = 0.0
        self._notification_animation = QPropertyAnimation(
            self, b"notification_progress"
        )
        self._notification_animation.setDuration(config.NOTIFICATION_FADE_DURATION)
        self._notification_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._notification_timer = QTimer(self)
        self._notification_timer.setSingleShot(True)
        self._notification_timer.timeout.connect(self._hide_notification)

        self._app_menu = AppMenu()
        self._app_menu.set_on_app_clicked(self._on_app_clicked)

        self._cover_loader = CoverLoader()

        self._media_player = MediaPlayer()
        self._media_player.set_owner(self)
        self._media_player.set_on_button(self._on_media_button)
        self._media_player.set_on_seek(self._seek_to)

        self._liked_screen = LikedScreen()
        self._liked_screen.set_owner(self)
        self._liked_screen.set_cover_loader(self._cover_loader)

        self._now_playing = NowPlaying()
        self._now_playing.set_owner(self)

        self._app1_launcher = App1Launcher()
        self._app1_launcher.set_owner(self)

        self._expanded_panel = ExpandedPanel()
        self._expanded_panel.set_owner(self)
        self.register_widget(self._expanded_panel)

        self._eq_bars = EqBars()
        self._eq_bars.set_owner(self)

        self._accent: tuple[int, int, int] = (180, 180, 190)

        # --- BassAnalyzer (файл → bass_curve) ---
        self._bass = BassAnalyzer()
        self._bass_adapter = BassAdapter(self._bass)

        # --- лампа ---
        self._lamp = LampController()
        self._lamp.set_analyzer(self._bass_adapter)
        self._lamp.status.connect(self._on_lamp_status)
        self._lamp.party_state_changed.connect(self._on_lamp_party_changed)
        self._lamp.start()

        # --- индикатор подключения (раз в секунду) ---
        self._lamp_state_timer = QTimer(self)
        self._lamp_state_timer.setInterval(1000)
        self._lamp_state_timer.timeout.connect(self._update_lamp_indicator)
        self._lamp_state_timer.start()

        self._weather = WeatherWidget()
        self._weather.set_owner(self)
        self._weather_app = WeatherApp()
        self._weather_app.set_owner(self)
        self._weather_service = WeatherService()
        self._weather_timer = QTimer(self)
        self._weather_timer.setInterval(config.WEATHER_REFRESH_MS)
        self._weather_timer.timeout.connect(self._fetch_weather)

        self._media_service = MediaService()
        self._search_screen = SearchScreen()
        self._search_screen.set_owner(self)
        self._search_screen.set_on_search(
            lambda q, on_result: self._media_service.search_async(
                q, on_result, limit=config.SEARCH_RESULTS_MAX
            )
        )
        self._search_screen.set_on_pick(self._on_track_picked)

        self._dl = DownloadManager(self._media_service)

        self._vlc_instance = None
        self._player = None
        if _VLC_OK:
            try:
                self._vlc_instance = vlc.Instance("--no-video", "--quiet")
                self._player = self._vlc_instance.media_player_new()
            except Exception as e:
                print(f"[vlc] ошибка инициализации: {e}")

        self._current_track: dict | None = None

        self._playlist: list[dict] = []
        self._playlist_index: int = -1
        self._is_wave_mode = False

        self._next_batch_pending = False
        self._pending_play_next = False

        self._auto_next_triggered = False
        self._current_played_seconds = 0.0

        self._player_position_timer = QTimer(self)
        self._player_position_timer.setInterval(config.PLAYER_POSITION_INTERVAL)
        self._player_position_timer.timeout.connect(self._update_player_position)

        self._pending_seek: float | None = None
        self._last_seek_ts = 0.0
        self._seek_timer = QTimer(self)
        self._seek_timer.setSingleShot(True)
        self._seek_timer.timeout.connect(self._flush_seek)

        self._play_retry_count = 0
        self._play_retry_timer = QTimer(self)
        self._play_retry_timer.setSingleShot(True)
        self._play_retry_timer.timeout.connect(self._retry_play)

        self._menu_button_rect: QRectF | None = None

        self._screen_fade = 1.0
        self._screen_fade_anim = QPropertyAnimation(self, b"screen_fade")
        self._screen_fade_anim.setDuration(config.SCREEN_FADE_MS)
        self._screen_fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._breath_t0 = time.monotonic()
        if config.SURFACE_BREATH_ENABLED:
            self._breath_timer = QTimer(self)
            self._breath_timer.setInterval(100)
            self._breath_timer.timeout.connect(self._tick_breath)
            self._breath_timer.start()
        else:
            self._breath_timer = None

        self._wave_random = random.Random()
        self._wave_spot_count = 4
        self._wave_spots = [i / self._wave_spot_count
                            for i in range(self._wave_spot_count)]
        self._wave_targets = list(self._wave_spots)
        self._wave_reseed_t = 1.0
        self._wave_angle = 0.0
        self._wave_reseed_elapsed = 0.0

        self._wave_timer = QTimer(self)
        self._wave_timer.setInterval(33)
        self._wave_timer.timeout.connect(self._tick_wave)
        if config.SURFACE_BREATH_ENABLED:
            self._wave_timer.start()

        self._compact_hover = False
        self._last_mouse_pos = None
        self._mouse_timer = QTimer(self)
        self._mouse_timer.setInterval(50)
        self._mouse_timer.timeout.connect(self._check_compact_hover)
        self._mouse_timer.start()

        QTimer.singleShot(1000, self._fetch_weather)
        if config.WEATHER_ENABLED:
            self._weather_timer.start()

    # ------------------------------------------------------------------ #
    def register_widget(self, widget) -> None:
        if hasattr(widget, "set_owner"):
            widget.set_owner(self)
        self._widgets.append(widget)

    # ------------------------------------------------------------------ #
    def _get_progress(self) -> float:
        return self._progress

    def _set_progress(self, value: float) -> None:
        self._progress = float(value)
        self.update()

    progress = pyqtProperty(float, fget=_get_progress, fset=_set_progress)

    def _get_hover_progress(self) -> float:
        return self._hover_progress

    def _set_hover_progress(self, value: float) -> None:
        self._hover_progress = float(value)
        self.update()

    hover_progress = pyqtProperty(
        float, fget=_get_hover_progress, fset=_set_hover_progress
    )

    def _get_content_progress(self) -> float:
        return self._content_progress

    def _set_content_progress(self, value: float) -> None:
        self._content_progress = float(value)
        self.update()

    content_progress = pyqtProperty(
        float, fget=_get_content_progress, fset=_set_content_progress
    )

    def _get_press_progress(self) -> float:
        return self._press_progress

    def _set_press_progress(self, value: float) -> None:
        self._press_progress = float(value)
        self.update()

    press_progress = pyqtProperty(
        float, fget=_get_press_progress, fset=_set_press_progress
    )

    def _get_notification_progress(self) -> float:
        return self._notification_progress

    def _set_notification_progress(self, value: float) -> None:
        self._notification_progress = float(value)
        self.update()

    notification_progress = pyqtProperty(
        float, fget=_get_notification_progress, fset=_set_notification_progress
    )

    def _get_screen_fade(self) -> float:
        return self._screen_fade

    def _set_screen_fade(self, value: float) -> None:
        self._screen_fade = float(value)
        self.update()

    screen_fade = pyqtProperty(
        float, fget=_get_screen_fade, fset=_set_screen_fade
    )

    def _get_target_height(self) -> float:
        return self._target_height

    def _set_target_height(self, value: float) -> None:
        self._target_height = float(value)
        self.update()

    target_height = pyqtProperty(
        float, fget=_get_target_height, fset=_set_target_height
    )

    # ------------------------------------------------------------------ #
    def _set_screen_target_height(self, screen: str) -> None:
        if screen == "weather_app":
            h = float(config.WEATHER_APP_HEIGHT)
            duration = config.WEATHER_APP_OPEN_MS
            easing = QEasingCurve.Type.OutBack
        elif screen == "now_playing":
            h = float(config.NOW_PLAYING_HEIGHT)
            duration = config.WEATHER_APP_OPEN_MS
            easing = QEasingCurve.Type.OutCubic
        elif screen == "app1":
            h = float(config.APP1_HEIGHT)
            duration = config.WEATHER_APP_OPEN_MS
            easing = QEasingCurve.Type.OutCubic
        elif screen == "liked":
            self._height_anim.stop()
            self._target_height = float(config.LIKED_APP_HEIGHT)
            self.update()
            return
        else:
            h = float(config.EXPANDED_HEIGHT)
            duration = config.WEATHER_APP_CLOSE_MS
            easing = QEasingCurve.Type.OutCubic

        if abs(h - self._target_height) < 0.5:
            return
        self._height_anim.stop()
        self._height_anim.setDuration(duration)
        self._height_anim.setEasingCurve(easing)
        self._height_anim.setStartValue(self._target_height)
        self._height_anim.setEndValue(h)
        self._height_anim.start()

    # ------------------------------------------------------------------ #
    def _spring_step(self) -> None:
        dt = config.SPRING_TICK_INTERVAL / 1000.0
        k = config.SPRING_STIFFNESS
        c = config.SPRING_DAMPING
        m = config.SPRING_MASS
        target = self._spring_target

        x = self._progress
        v = self._spring_velocity

        a = (-k * (x - target) - c * v) / m
        v += a * dt
        x += v * dt

        if x < 0.0:
            x = 0.0
            v = 0.0
        elif x > 1.0:
            x = 1.0
            v = 0.0

        self._spring_velocity = v
        self._set_progress(x)

        if (abs(x - target) < config.SPRING_EPSILON_POS
                and abs(v) < config.SPRING_EPSILON_VEL):
            self._set_progress(target)
            self._spring_velocity = 0.0
            self._spring_timer.stop()

    def _start_spring(self, target: float) -> None:
        self._spring_target = target
        if not config.SPRING_ENABLED:
            self._set_progress(target)
            return
        self._spring_timer.start()

    # ------------------------------------------------------------------ #
    def _visible_rect(self) -> QRectF:
        t = self._progress
        w = config.COLLAPSED_WIDTH + (config.EXPANDED_WIDTH - config.COLLAPSED_WIDTH) * t
        h = config.COLLAPSED_HEIGHT + (self._target_height - config.COLLAPSED_HEIGHT) * t
        x = (self.width() - w) / 2.0
        y = 0.0
        return QRectF(x, y, w, h)

    # ------------------------------------------------------------------ #
    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._sync_widgets()

    def closeEvent(self, event) -> None:
        if self._player is not None:
            try:
                self._player.stop()
            except Exception:
                pass
        self._player_position_timer.stop()
        self._seek_timer.stop()
        self._play_retry_timer.stop()
        self._dl.cleanup_all()
        self._cover_loader.shutdown()
        self._media_service.shutdown()
        self._weather_service.shutdown()
        self._weather_timer.stop()
        if self._breath_timer is not None:
            self._breath_timer.stop()
        self._wave_timer.stop()
        self._mouse_timer.stop()
        self._lamp_state_timer.stop()
        try:
            self._lamp.shutdown()
        except Exception:
            pass
        super().closeEvent(event)

    # ------------------------------------------------------------------ #
    def _breath_alpha(self) -> int:
        if not config.SURFACE_BREATH_ENABLED:
            return config.SURFACE_BORDER_COLOR[3]
        elapsed = (time.monotonic() - self._breath_t0) * 1000.0
        phase = (elapsed % config.SURFACE_BREATH_PERIOD_MS) / config.SURFACE_BREATH_PERIOD_MS
        wave = 0.5 - 0.5 * math.cos(phase * 2.0 * math.pi)
        return int(
            config.SURFACE_BREATH_ALPHA_MIN
            + (config.SURFACE_BREATH_ALPHA_MAX - config.SURFACE_BREATH_ALPHA_MIN) * wave
        )

    def _tick_breath(self) -> None:
        if self._progress < 0.5:
            self.update()

    def _tick_wave(self) -> None:
        if self._progress >= 0.5:
            return

        dt = 33 / 1000.0
        self._wave_angle = (self._wave_angle + 30.0 * dt) % 360.0

        RESEED_SEC = 2.5
        self._wave_reseed_elapsed += dt
        if self._wave_reseed_elapsed >= RESEED_SEC:
            self._wave_reseed_elapsed = 0.0
            self._wave_reseed_t = 0.0
            n = self._wave_spot_count
            base = self._wave_random.random()
            targets = []
            for i in range(n):
                pos = (base + i / n
                       + self._wave_random.uniform(-0.08, 0.08)) % 1.0
                targets.append(pos)
            self._wave_targets = targets

        if self._wave_reseed_t < 1.0:
            self._wave_reseed_t = min(1.0, self._wave_reseed_t + dt / 0.8)
            t = self._wave_reseed_t
            t = t * t * (3.0 - 2.0 * t)
            for i in range(self._wave_spot_count):
                a = self._wave_spots[i]
                b = self._wave_targets[i]
                diff = (b - a + 0.5) % 1.0 - 0.5
                self._wave_spots[i] = (a + diff * t) % 1.0

        self.update()

    def _check_compact_hover(self) -> None:
        if self._is_expanded or self._last_mouse_pos is None:
            if self._compact_hover:
                self._compact_hover = False
                pulse = self._pulse_widget()
                if pulse is not None and hasattr(pulse, "set_hover"):
                    pulse.set_hover(False)
            return
        pulse = self._pulse_widget()
        if pulse is None or not hasattr(pulse, "cover_rect") or not pulse.has_cover():
            if self._compact_hover:
                self._compact_hover = False
                if pulse is not None and hasattr(pulse, "set_hover"):
                    pulse.set_hover(False)
            return
        rect = self._visible_rect()
        inside = pulse.cover_rect(rect).contains(self._last_mouse_pos)
        if inside != self._compact_hover:
            self._compact_hover = inside
            if hasattr(pulse, "set_hover"):
                pulse.set_hover(inside)

    # ------------------------------------------------------------------ #
    def _make_wave_gradient(self, rect: QRectF,
                            alpha_bright: int, alpha_dim: int
                            ) -> QConicalGradient:
        ar, ag, ab = self._accent
        grad = QConicalGradient(rect.center(), self._wave_angle)

        ordered = sorted(self._wave_spots)
        if not ordered:
            grad.setColorAt(0.0, QColor(ar, ag, ab, alpha_dim))
            grad.setColorAt(1.0, QColor(ar, ag, ab, alpha_dim))
            return grad

        for pos in ordered:
            grad.setColorAt(pos, QColor(ar, ag, ab, alpha_bright))

        for i in range(len(ordered)):
            p1 = ordered[i]
            p2 = ordered[(i + 1) % len(ordered)]
            if len(ordered) == 1:
                mid = (p1 + 0.5) % 1.0
            else:
                if p2 > p1:
                    mid = ((p1 + p2) / 2.0) % 1.0
                else:
                    mid = ((p1 + p2 + 1.0) / 2.0) % 1.0
            if abs(mid - p1) > 0.01:
                grad.setColorAt(mid, QColor(ar, ag, ab, alpha_dim))

        at_zero = any(abs(p) < 0.01 or abs(p - 1.0) < 0.01 for p in ordered)
        edge = alpha_bright if at_zero else alpha_dim
        grad.setColorAt(0.0, QColor(ar, ag, ab, edge))
        grad.setColorAt(1.0, QColor(ar, ag, ab, edge))
        return grad

    # ------------------------------------------------------------------ #
    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = self._visible_rect()
        path = render.build_path(rect)

        render.draw_glass(painter, rect, path)

        if self._progress < 0.5:
            for w, a_bright, a_dim in (
                (6.0, 40, 8),
                (4.0, 70, 15),
                (2.5, 120, 30),
            ):
                grad = self._make_wave_gradient(rect, a_bright, a_dim)
                pen = QPen(QBrush(grad), w)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawPath(path)

            grad = self._make_wave_gradient(rect, 255, 90)
            pen = QPen(QBrush(grad), 2.0)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        if config.HOVER_ENABLED and self._hover_progress > 0.0:
            hr, hg, hb = config.HOVER_COLOR
            ha = int(config.HOVER_MAX_ALPHA * self._hover_progress)
            if ha > 0:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(hr, hg, hb, ha))
                painter.drawPath(path)

        cp = self._content_progress
        fade = self._screen_fade
        slide = (1.0 - fade) * config.SCREEN_FADE_SLIDE_PX

        painter.save()
        painter.setClipPath(path, Qt.ClipOperation.IntersectClip)
        if slide > 0:
            painter.translate(0, -slide)

        if self._current_screen == "menu":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._app_menu.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        elif self._current_screen == "media":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._media_player.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        elif self._current_screen == "search":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._search_screen.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        elif self._current_screen == "liked":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._liked_screen.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        elif self._current_screen == "now_playing":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._now_playing.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        elif self._current_screen == "app1":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._app1_launcher.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        elif self._current_screen == "weather_app":
            alpha = max(0.0, min(1.0, self._progress)) * fade
            self._weather_app.draw(painter, rect, alpha, cp)
            painter.restore()
            self._draw_back_button(painter, rect, alpha)
        else:
            for w in self._widgets:
                if getattr(w, "is_active", False):
                    alpha = self._widget_alpha(w)
                    w.draw(painter, rect, alpha, cp)
            if self._eq_bars.is_active:
                self._eq_bars.set_accent(self._accent)
                self._eq_bars.draw(painter, rect, 1.0 - self._progress, cp)
            if self._progress < 0.5:
                self._weather.draw(painter, rect, 1.0 - self._progress * 2, cp)
            painter.restore()
            if self._progress > 0.5:
                self._draw_menu_button(painter, rect)
            else:
                self._menu_button_rect = None

        if self._notification_active and self._notification_progress > 0.0:
            self._notification.draw(painter, rect, self._notification_progress)

    def _widget_alpha(self, widget) -> float:
        name = getattr(widget, "name", "")
        if name == "expanded":
            base = max(0.0, min(1.0, self._progress))
            return base * (1.0 - self._notification_progress)
        return max(0.0, min(1.0, 1.0 - self._progress))

    # ------------------------------------------------------------------ #
    def _fetch_weather(self) -> None:
        if not config.WEATHER_ENABLED:
            return
        self._weather_service.fetch_async(self._on_weather_ready)

    def _on_weather_ready(self, data) -> None:
        if data is None:
            return
        self._weather.set_weather(data["code"], data["temp"])
        self._weather_app.set_data(data)
        self.update()

    # ------------------------------------------------------------------ #
    def _start_screen_fade(self) -> None:
        self._screen_fade_anim.stop()
        self._screen_fade_anim.setStartValue(0.0)
        self._screen_fade_anim.setEndValue(1.0)
        self._screen_fade_anim.start()

    # ------------------------------------------------------------------ #
    def _draw_menu_button(self, painter: QPainter, rect: QRectF) -> None:
        s = config.MENU_BUTTON_SIZE
        m = config.MENU_BUTTON_MARGIN
        br = QRectF(rect.right() - m - s, rect.top() + m, s, s)
        self._menu_button_rect = br

        pressed = (self._pressed_name == "__menu__"
                   and self._press_progress > 0.0)
        scale = (1.0 - (1.0 - config.PRESS_SCALE_MIN) * self._press_progress
                 if pressed else 1.0)
        c = br.center()
        w = br.width() * scale
        h = br.height() * scale
        dr = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

        bg = config.MENU_BUTTON_BG
        extra = int(config.PRESS_DARKEN_ALPHA * self._press_progress) if pressed else 0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                      min(255, bg[3] + extra))))
        painter.drawEllipse(dr)
        r, g, b = config.MENU_BUTTON_COLOR
        painter.setPen(QPen(QColor(r, g, b, 255), 1.6))
        cx = dr.center().x()
        cy = dr.center().y()
        for dy in (-4.0, 0.0, 4.0):
            painter.drawLine(int(cx - 4.5), int(cy + dy),
                             int(cx + 4.5), int(cy + dy))

    def _back_button_rect(self, rect: QRectF) -> QRectF:
        s = config.MENU_BUTTON_SIZE
        m = config.MENU_BUTTON_MARGIN
        return QRectF(rect.left() + m, rect.top() + m, s, s)

    def _draw_back_button(self, painter: QPainter, rect: QRectF,
                          alpha: float) -> None:
        br = self._back_button_rect(rect)
        pressed = (self._pressed_name == "__back__"
                   and self._press_progress > 0.0)
        scale = (1.0 - (1.0 - config.PRESS_SCALE_MIN) * self._press_progress
                 if pressed else 1.0)
        c = br.center()
        w = br.width() * scale
        h = br.height() * scale
        dr = QRectF(c.x() - w / 2, c.y() - h / 2, w, h)

        bg = config.MENU_BUTTON_BG
        extra = int(config.PRESS_DARKEN_ALPHA * self._press_progress) if pressed else 0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                      int((bg[3] + extra) * alpha))))
        painter.drawEllipse(dr)
        r, g, b = config.MENU_BUTTON_COLOR
        painter.setPen(QPen(QColor(r, g, b, int(255 * alpha)), 1.8))
        cx = dr.center().x()
        cy = dr.center().y()
        painter.drawLine(int(cx + 3.5), int(cy - 4.5), int(cx - 3.5), int(cy))
        painter.drawLine(int(cx - 3.5), int(cy), int(cx + 3.5), int(cy + 4.5))

    # ------------------------------------------------------------------ #
    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        if not config.HOVER_ENABLED:
            return
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self._hover_progress)
        self._hover_animation.setEndValue(1.0)
        self._hover_animation.start()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        if not config.HOVER_ENABLED:
            return
        self._hover_animation.stop()
        self._hover_animation.setStartValue(self._hover_progress)
        self._hover_animation.setEndValue(0.0)
        self._hover_animation.start()

    # ------------------------------------------------------------------ #
    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event) -> None:
        if not event.mimeData().hasUrls():
            event.ignore()
            return
        url = event.mimeData().urls()[0]
        path = url.toLocalFile()
        if not path:
            event.ignore()
            return
        ok, result = app_manager.add_app_path(path)
        if ok:
            self.notify(f"Добавлено: {result}")
            if self._current_screen == "app1":
                self._app1_launcher.set_apps(app_manager.load_apps())
        else:
            self.notify(result)
        event.acceptProposedAction()

    # ------------------------------------------------------------------ #
    def _point_in_shape(self, x: float, y: float) -> bool:
        rect = self._visible_rect()
        if not rect.contains(QRectF(x, y, 1, 1).topLeft()):
            return False
        r = min(config.CORNER_RADIUS, rect.height() / 2, rect.width() / 2)
        if x < rect.left() + r and y > rect.bottom() - r:
            dx = x - (rect.left() + r)
            dy = y - (rect.bottom() - r)
            if dx * dx + dy * dy > r * r:
                return False
        if x > rect.right() - r and y > rect.bottom() - r:
            dx = x - (rect.right() - r)
            dy = y - (rect.bottom() - r)
            if dx * dx + dy * dy > r * r:
                return False
        return True

    # ------------------------------------------------------------------ #
    def _start_press(self, owner, name: str) -> None:
        self._pressed_owner = owner
        self._pressed_name = name
        self._press_animation.stop()
        self._press_animation.setStartValue(0.0)
        self._press_animation.setEndValue(1.0)
        self._press_animation.start()

    def _end_press(self) -> None:
        if self._pressed_name is None:
            return
        self._press_animation.stop()
        self._press_animation.setStartValue(self._press_progress)
        self._press_animation.setEndValue(0.0)
        self._press_animation.start()
        QTimer.singleShot(config.PRESS_DURATION_MS + 20,
                          self._clear_pressed_name)

    def _clear_pressed_name(self) -> None:
        self._pressed_owner = None
        self._pressed_name = None

    def _start_stagger(self) -> None:
        self._content_animation.stop()
        self._content_animation.setStartValue(0.0)
        self._content_animation.setEndValue(1.0)
        self._content_animation.start()

    # ------------------------------------------------------------------ #
    def _pulse_widget(self):
        for w in self._widgets:
            if getattr(w, "name", "") == "pulse":
                return w
        return None

    def _is_compact_cover_hit(self, pos) -> bool:
        if self._is_expanded:
            return False
        if self._current_track is None:
            return False
        pulse = self._pulse_widget()
        if pulse is None or not hasattr(pulse, "has_cover") or not pulse.has_cover():
            return False
        return pulse.cover_rect(self._visible_rect()).contains(pos)

    # ------------------------------------------------------------------ #
    def mousePressEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        if not self._point_in_shape(pos.x(), pos.y()):
            return

        if self._notification_active:
            self._hide_notification()
            return

        if self._is_compact_cover_hit(pos):
            pulse = self._pulse_widget()
            if pulse is not None and hasattr(pulse, "press_bounce"):
                pulse.press_bounce()
            self._current_screen = "media"
            if not self._is_expanded:
                self.toggle_state()
            else:
                self._start_stagger()
                self.update()
            return

        rect = self._visible_rect()

        if self._current_screen in ("menu", "media", "search", "liked",
                                    "weather_app", "app1", "now_playing"):
            if self._back_button_rect(rect).contains(pos):
                self._start_press(None, "__back__")
                return

        if self._current_screen == "panel" and self._progress > 0.5:
            if self._menu_button_rect is not None \
                    and self._menu_button_rect.contains(pos):
                self._start_press(None, "__menu__")
                return
            res = self._expanded_panel.on_click(pos.x(), pos.y())
            if res is not None:
                self._handle_lamp_action(res)
                return

        if self._current_screen == "menu":
            app_id = self._app_menu.on_click(pos.x(), pos.y())
            if app_id:
                self._start_press(self._app_menu, app_id)
                return

        if self._current_screen == "media":
            btn = self._media_player.on_click(pos.x(), pos.y())
            if btn:
                if btn == "__seek__":
                    return
                if btn == "open_now_playing":
                    self._open_now_playing()
                    return
                self._start_press(self._media_player, btn)
                return

        if self._current_screen == "now_playing":
            res = self._now_playing.on_click(pos.x(), pos.y())
            if isinstance(res, tuple) and res[0] == "__seek_line__":
                self._seek_to(res[1])
                return
            if res == "__wave__":
                self._start_wave()
            return

        if self._current_screen == "app1":
            res = self._app1_launcher.on_click(pos.x(), pos.y())
            if res == "__plus__":
                self._app1_launcher.set_loading()
                QTimer.singleShot(50, self._scan_apps_async)
                return
            if res:
                ok = app_manager.open_app(res)
                if ok:
                    self.notify(f"Запускаю: {res}")
                else:
                    self.notify(f"Не удалось запустить: {res}")
            return

        if self._current_screen == "search":
            track = self._search_screen.on_click(pos.x(), pos.y())
            if track:
                self._start_press(self._search_screen, "__row__")
                return

        if self._current_screen == "liked":
            res = self._liked_screen.on_click(pos.x(), pos.y())
            if res == "__refresh__":
                self._refresh_liked()
                return
            if isinstance(res, dict):
                self._on_track_picked(res)
            return

        if self._current_screen == "weather_app":
            return

        self.toggle_state()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if (self._current_screen == "media"
                and self._media_player.is_dragging()):
            self._media_player.on_release()
            return

        if (self._current_screen == "liked"
                and self._liked_screen.is_scrollbar_dragging()):
            self._liked_screen.on_scrollbar_release()
            return

        if (self._current_screen == "app1"
                and self._app1_launcher.is_scrollbar_dragging()):
            self._app1_launcher.on_scrollbar_release()
            return

        if (self._current_screen == "panel"
                and self._expanded_panel.is_dragging()):
            self._expanded_panel.on_release()
            return

        if self._pressed_name is None:
            return

        name = self._pressed_name
        pos = event.position()
        rect = self._visible_rect()

        if name == "__back__":
            if self._back_button_rect(rect).contains(pos):
                if self._current_screen == "search":
                    self._search_screen.deactivate()

                if self._current_screen == "liked":
                    self._current_screen = "media"
                elif self._current_screen == "now_playing":
                    self._current_screen = "media"
                elif self._current_screen == "weather_app":
                    self._current_screen = "menu"
                elif self._current_screen == "app1":
                    self._current_screen = "menu"
                elif self._current_screen == "media":
                    self._current_screen = "menu"
                elif self._current_screen == "menu":
                    self._current_screen = "panel"
                elif self._current_screen == "search":
                    self._current_screen = "media"
                else:
                    self._current_screen = "menu"

                self._set_screen_target_height(self._current_screen)
                self._start_stagger()
                self._start_screen_fade()
                self.update()

        elif name == "__menu__":
            if self._menu_button_rect is not None \
                    and self._menu_button_rect.contains(pos):
                self._current_screen = "menu"
                self._set_screen_target_height(self._current_screen)
                self._start_stagger()
                self._start_screen_fade()
                self.update()

        elif self._pressed_owner is self._app_menu:
            app_id = self._app_menu.on_click(pos.x(), pos.y())
            if app_id == name:
                self._on_app_clicked(app_id)
        elif self._pressed_owner is self._media_player:
            btn = self._media_player.on_click(pos.x(), pos.y())
            if btn == name:
                self._on_media_button(btn)
        elif self._pressed_owner is self._search_screen:
            track = self._search_screen.on_click(pos.x(), pos.y())
            if track:
                self._on_track_picked(track)

        self._end_press()

    # ------------------------------------------------------------------ #
    def mouseMoveEvent(self, event) -> None:
        self._last_mouse_pos = event.position()
        if self._current_screen == "media" and self._media_player.is_dragging():
            self._media_player.on_drag(event.position().x())
            return
        if self._current_screen == "liked" \
                and self._liked_screen.is_scrollbar_dragging():
            self._liked_screen.on_scrollbar_drag(event.position().y())
            return
        if self._current_screen == "app1" \
                and self._app1_launcher.is_scrollbar_dragging():
            self._app1_launcher.on_scrollbar_drag(event.position().y())
            return
        if self._current_screen == "panel" \
                and self._expanded_panel.is_dragging():
            if self._expanded_panel.on_drag(event.position().x(),
                                            event.position().y()):
                self._lamp.set_brightness(
                    self._expanded_panel.get_brightness()
                )
            return
        if self._current_screen == "search":
            pos = event.position()
            self._search_screen.on_hover(pos.x(), pos.y())
        if self._current_screen == "liked":
            pos = event.position()
            self._liked_screen.on_hover(pos.x(), pos.y())
        if self._current_screen == "app1":
            pos = event.position()
            self._app1_launcher.on_hover(pos.x(), pos.y())
        if self._current_screen == "menu":
            pos = event.position()
            self._app_menu.on_hover(pos.x(), pos.y())
        super().mouseMoveEvent(event)

    # ------------------------------------------------------------------ #
    def wheelEvent(self, event) -> None:
        if self._current_screen == "liked":
            delta = event.angleDelta().y()
            steps = int(delta / 120)
            if steps != 0:
                self._liked_screen.on_scroll(steps)
            event.accept()
            return
        if self._current_screen == "now_playing":
            delta = event.angleDelta().y()
            steps = int(delta / 120)
            if steps != 0:
                self._now_playing.on_scroll(steps)
            event.accept()
            return
        if self._current_screen == "app1":
            delta = event.angleDelta().y()
            steps = int(delta / 120)
            if steps != 0:
                self._app1_launcher.on_scroll(steps)
            event.accept()
            return
        super().wheelEvent(event)

    # ------------------------------------------------------------------ #
    def keyPressEvent(self, event) -> None:
        if self._current_screen == "search":
            if event.key() == Qt.Key.Key_Escape:
                self._search_screen.deactivate()
                self._current_screen = "media"
                self._set_screen_target_height(self._current_screen)
                self._start_stagger()
                self._start_screen_fade()
                self.update()
                return
            if self._search_screen.handle_key(event):
                self.update()
                return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ #
    #  LAMP                                                              #
    # ------------------------------------------------------------------ #
    def _handle_lamp_action(self, action) -> None:
        if isinstance(action, tuple):
            name, value = action
            if name == "__lamp_color__":
                self._lamp.set_color(value)
                self._expanded_panel.set_active_color(value)
                self._expanded_panel.set_lamp_on(True)
            elif name == "__lamp_brightness__":
                self._lamp.set_brightness(value)
            return

        if action == "__lamp_on__":
            self._lamp.power_on()
            self._expanded_panel.set_lamp_on(True)
            self._expanded_panel.set_active_color(None)
            self._expanded_panel.set_party_state(False)
            self._lamp.party_stop()
            return

        if action == "__lamp_off__":
            self._lamp.party_stop()
            self._lamp.power_off()
            self._expanded_panel.set_lamp_on(False)
            self._expanded_panel.set_party_state(False)
            return

        if action == "__lamp_party__":
            if self._expanded_panel.is_party_on():
                self._lamp.party_stop()
                self._expanded_panel.set_party_state(False)
            else:
                self._lamp.party_start_bass(self._accent)
                self._expanded_panel.set_party_state(True)
                self._expanded_panel.set_active_color(None)
            return

    def _on_lamp_status(self, text: str) -> None:
        print(f"[lamp] {text}")

    def _on_lamp_party_changed(self, on: bool) -> None:
        self._expanded_panel.set_party_state(on)

    def _update_lamp_indicator(self) -> None:
        try:
            connected = self._lamp.is_connected()
        except Exception:
            connected = False
        self._expanded_panel.set_connected(connected)

    # ------------------------------------------------------------------ #
    def _on_app_clicked(self, app_id: str) -> None:
        if app_id == "media":
            self._current_screen = "media"
            self._set_screen_target_height(self._current_screen)
            self._start_stagger()
            self._start_screen_fade()
            self.update()
            return
        if app_id == "app2":
            self._current_screen = "weather_app"
            self._set_screen_target_height(self._current_screen)
            self._start_stagger()
            self._start_screen_fade()
            self.update()
            return
        if app_id == "app1":
            self._current_screen = "app1"
            self._set_screen_target_height(self._current_screen)
            self._start_stagger()
            self._start_screen_fade()
            self._app1_launcher.set_apps(app_manager.load_apps())
            self.update()
            return
        print(f"[app_menu] неизвестное приложение: {app_id}")

    def _scan_apps_async(self) -> None:
        added, total = app_manager.scan_and_merge()
        if self._current_screen == "app1":
            self._app1_launcher.set_apps(app_manager.load_apps())
        if added > 0:
            self.notify(f"Добавлено: {added}, всего: {total}")
        else:
            self.notify(f"Новых приложений не найдено (всего: {total})")

    def _on_media_button(self, btn: str) -> None:
        if btn == "search":
            self._current_screen = "search"
            self._set_screen_target_height(self._current_screen)
            self._search_screen.activate()
            self._start_stagger()
            self._start_screen_fade()
            self.update()
            self.raise_()
            self.activateWindow()
            self.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        if btn == "like":
            self._open_liked()
            return
        if btn == "play":
            self._toggle_play_pause()
            return
        if btn == "next":
            self._send_feedback_skip()
            self._play_next(1)
            return
        if btn == "prev":
            self._play_next(-1)
            return
        if btn == "wave":
            self._start_wave()
            return
        print(f"[media] кнопка: {btn}")

    def _open_liked(self) -> None:
        self._current_screen = "liked"
        self._set_screen_target_height(self._current_screen)
        self._start_stagger()
        self._start_screen_fade()
        self.update()

        if self._liked_screen.get_tracks():
            return

        def on_loaded(tracks):
            if self._current_screen == "liked":
                self._liked_screen.set_tracks(tracks)
                self.update()

        self._media_service.get_liked_tracks_async(on_loaded, force_refresh=False)

    def _refresh_liked(self) -> None:
        self._liked_screen.set_refreshing(True)

        def on_loaded(tracks):
            if self._current_screen == "liked":
                self._liked_screen.set_tracks(tracks)
                self.update()
            else:
                self._liked_screen.set_refreshing(False)

        self._media_service.get_liked_tracks_async(
            on_loaded, force_refresh=True
        )

    def _open_now_playing(self) -> None:
        if self._current_track is None:
            return
        self._current_screen = "now_playing"
        self._set_screen_target_height(self._current_screen)
        self._start_stagger()
        self._start_screen_fade()
        self.update()

        self._now_playing.set_track(self._current_track)

        if self._media_player._cover is not None:
            self._now_playing.set_cover(self._media_player._cover)

        self._now_playing.set_loading()
        self._media_service.get_lyrics_async(
            self._current_track,
            self._on_lyrics_ready,
        )

    def _on_lyrics_ready(self, text: str | None) -> None:
        if self._current_screen != "now_playing":
            return
        self._now_playing.set_lyrics(text)
        self.update()

    # ------------------------------------------------------------------ #
    def _on_track_picked(self, track: dict) -> None:
        print(f"[media] выбран трек: {track['title']} — {track['artist']}")

        prev_screen = self._current_screen

        self._play_retry_timer.stop()
        self._play_retry_count = 0

        self._search_screen.deactivate()
        self._current_screen = "media"
        self._set_screen_target_height(self._current_screen)
        self._is_wave_mode = False
        self._start_stagger()
        self._start_screen_fade()

        if prev_screen == "liked":
            self._playlist = self._liked_screen.get_tracks()
            self._playlist_index = self._find_index(track)
            start = max(0, self._playlist_index)
            end = min(len(self._playlist), self._playlist_index + 2)
            self._dl.prefetch(self._playlist[start:end])
            self._prefetch_covers(self._playlist[start:end])
        else:
            self._playlist = self._search_screen.get_results()
            self._playlist_index = self._find_index(track)
            self._dl.prefetch(self._playlist)
            self._prefetch_covers(self._playlist)

        self._play_track(track)
        self.update()

    def _find_index(self, track: dict) -> int:
        for i, t in enumerate(self._playlist):
            if t.get("id") == track.get("id"):
                return i
        return -1

    # ------------------------------------------------------------------ #
    def _prefetch_covers(self, tracks: list[dict]) -> None:
        if not config.COVER_PREFETCH_ENABLED:
            return
        for t in tracks:
            url = t.get("cover_url")
            if url:
                self._cover_loader.load(url, lambda pm: None)

    def _load_cover_for(self, track: dict) -> None:
        url = track.get("cover_url")
        self._media_player.expect_cover(url)
        pulse = self._pulse_widget()
        if pulse is not None and hasattr(pulse, "expect_cover"):
            pulse.expect_cover(url)
        if not url:
            return

        def on_loaded(pm):
            self._media_player.set_cover(pm, url)
            if pulse is not None and hasattr(pulse, "set_cover"):
                pulse.set_cover(pm, url)

            if (pm is not None
                    and self._current_track is not None
                    and self._current_track.get("id") == track.get("id")):
                self._accent = self._media_player.accent()
                if self._eq_bars is not None:
                    self._eq_bars.set_accent(self._accent)
                if self._current_screen == "now_playing":
                    self._now_playing.set_cover(pm)
                self._lamp.set_party_accent(self._accent)
            self.update()

        self._cover_loader.load(url, on_loaded)

    # ------------------------------------------------------------------ #
    def _seek_to(self, seconds: float) -> None:
        self._pending_seek = seconds
        now = time.monotonic()
        elapsed_ms = (now - self._last_seek_ts) * 1000.0
        if elapsed_ms >= SEEK_THROTTLE_MS:
            self._flush_seek()
        elif not self._seek_timer.isActive():
            self._seek_timer.start(int(SEEK_THROTTLE_MS - elapsed_ms))

    def _flush_seek(self) -> None:
        self._seek_timer.stop()
        if self._pending_seek is None:
            return
        seconds = self._pending_seek
        self._pending_seek = None
        self._last_seek_ts = time.monotonic()

        if self._player is not None:
            try:
                self._player.set_time(int(seconds * 1000))
            except Exception:
                pass

        self._auto_next_triggered = False
        self._current_played_seconds = seconds
        try:
            dur = self._player.get_length() / 1000.0 if self._player else 0.0
        except Exception:
            dur = self._media_player._duration
        self._media_player.set_position(seconds, dur)
        if self._current_screen == "now_playing":
            self._now_playing.set_position(seconds, dur)
        self.update()

    # ------------------------------------------------------------------ #
    def reset_wave_history(self) -> None:
        try:
            self._media_service.reset_history()
        except Exception as e:
            print(f"[history] ошибка сброса: {e}")
            return
        self.notify("История волны сброшена")

    # ------------------------------------------------------------------ #
    def _start_wave(self) -> None:
        print("[wave] старт (async)")
        self._is_wave_mode = True
        self._current_screen = "media"
        self._set_screen_target_height(self._current_screen)
        self._next_batch_pending = False
        self._pending_play_next = False
        self._start_stagger()
        self._start_screen_fade()

        reset = not self._media_service.has_history()

        def on_start_ready(batch):
            if not self._is_wave_mode:
                return
            if not batch:
                print("[wave] не удалось получить пачку")
                return
            self._playlist = batch
            self._playlist_index = 0
            self._dl.prefetch(batch)
            self._prefetch_covers(batch)
            self._play_retry_count = 0
            self._play_track(batch[0])
            self.update()
            self._prefetch_next_wave_batch()

        self._media_service.wave_start_async(
            config.WAVE_BATCH_SIZE, reset, on_start_ready
        )

    def _prefetch_next_wave_batch(self) -> None:
        if self._next_batch_pending:
            return
        self._next_batch_pending = True

        def on_next_ready(batch):
            self._next_batch_pending = False
            if not self._is_wave_mode:
                return
            if batch:
                self._playlist.extend(batch)
                self._dl.prefetch(batch)
                self._prefetch_covers(batch)
                print(f"[wave] следующая пачка добавлена: {len(batch)}")
            else:
                print("[wave] следующая пачка пустая")

            if self._pending_play_next:
                self._pending_play_next = False
                self._play_next(1)

        self._media_service.wave_next_batch_async(
            config.WAVE_BATCH_SIZE, on_next_ready
        )

    # ------------------------------------------------------------------ #
    def _play_track(self, track: dict) -> None:
        self._play_retry_timer.stop()
        self._play_retry_count = 0

        if self._player is None:
            print("[player] VLC недоступен")
            return

        self._player_position_timer.stop()

        try:
            self._player.stop()
        except Exception:
            pass

        self._current_track = track
        self._media_player.set_current_track(track)
        self._media_player.set_playing(False)
        self._eq_bars.set_playing(False)
        self._current_played_seconds = 0.0
        self._auto_next_triggered = False

        self._bass_adapter.set_track(track.get("id"))
        self._bass_adapter.set_position(0.0)

        if self._current_screen == "now_playing":
            self._now_playing.set_track(track)
            if self._media_player._cover is not None:
                self._now_playing.set_cover(self._media_player._cover)
            self._now_playing.set_loading()
            self._media_service.get_lyrics_async(
                track, self._on_lyrics_ready
            )

        self._media_player.set_track(
            track["title"], track["artist"], 0.0, track["duration_ms"] / 1000.0
        )
        self._load_cover_for(track)

        self._dl.get_path_async(
            track,
            lambda p, _t=track: self._on_track_path_ready(_t, p)
        )

    def _on_track_path_ready(self, track: dict, path: str | None) -> None:
        if self._current_track is None:
            return
        if self._current_track.get("id") != track.get("id"):
            return

        if not path or not os.path.exists(path) or os.path.getsize(path) == 0:
            print(f"[player] файл не готов: {path}")
            if self._play_retry_count < PLAY_RETRY_MAX:
                self._play_retry_count += 1
                if self._play_retry_count == 1:
                    self.notify("Загрузка трека…")
                self._play_retry_timer.start(PLAY_RETRY_DELAY_MS
                                             * self._play_retry_count)
            return

        tid = track.get("id")
        if tid and not self._bass.has_curve(str(tid)):
            def _analyze(path=path, tid=tid):
                try:
                    self._bass.analyze_file(path, str(tid), save_to_disk=False)
                except Exception as e:
                    print(f"[bass] analyze error: {e}")
            threading.Thread(target=_analyze, daemon=True).start()

        if self._player is None:
            return

        media = self._vlc_instance.media_new(path)
        self._player.set_media(media)
        self._player.audio_set_volume(int(config.PLAYER_VOLUME * 100))
        self._player.play()
        self._media_player.set_playing(True)
        self._eq_bars.set_playing(True)
        self._player_position_timer.start()
        self._play_retry_count = 0
        self._auto_next_triggered = False

        self._sync_widgets()

        if self._is_wave_mode:
            self._media_service.wave_feedback_started(track)
            if (self._playlist_index >= 0
                    and len(self._playlist) - self._playlist_index
                    <= config.WAVE_PREFETCH_THRESHOLD):
                self._prefetch_next_wave_batch()

        if self._playlist_index >= 0:
            self._dl.cleanup_old(self._playlist_index, self._playlist)

    def _retry_play(self) -> None:
        if self._current_track is None:
            return
        self._play_track(self._current_track)

    def _play_next(self, delta: int) -> None:
        if not self._playlist:
            print("[player] плейлист пуст")
            return
        if self._playlist_index < 0:
            self._playlist_index = 0
        else:
            new_index = self._playlist_index + delta
            if new_index >= len(self._playlist):
                if self._is_wave_mode:
                    if self._next_batch_pending or not self._pending_play_next:
                        self._pending_play_next = True
                        self._prefetch_next_wave_batch()
                        print("[player] ждём следующую пачку")
                        return
                    else:
                        print("[player] пачка всё ещё не пришла")
                        return
                else:
                    print("[player] конец плейлиста")
                    try:
                        self._player.stop()
                    except Exception:
                        pass
                    self._media_player.set_playing(False)
                    self._eq_bars.set_playing(False)
                    self._player_position_timer.stop()
                    return
            if new_index < 0:
                new_index = 0
            self._playlist_index = new_index

        track = self._playlist[self._playlist_index]
        print(f"[player] переключение: {track['title']} — {track['artist']}")
        self._play_retry_count = 0
        self._play_track(track)

    def _toggle_play_pause(self) -> None:
        if self._player is None:
            return
        if self._player.get_media() is None:
            return
        if self._player.is_playing():
            self._player.pause()
            self._media_player.set_playing(False)
            self._eq_bars.set_playing(False)
        else:
            self._player.play()
            self._media_player.set_playing(True)
            self._eq_bars.set_playing(True)

    def _send_feedback_skip(self) -> None:
        if not self._is_wave_mode or self._current_track is None:
            return
        self._media_service.wave_feedback_skip(
            self._current_track, self._current_played_seconds
        )

    def _send_feedback_finished(self) -> None:
        if not self._is_wave_mode or self._current_track is None:
            return
        self._media_service.wave_feedback_finished(
            self._current_track, self._current_played_seconds
        )

    def _update_player_position(self) -> None:
        if self._player is None or self._current_track is None:
            return

        playing = self._player.is_playing()
        self._media_player.set_playing(playing)
        self._eq_bars.set_playing(playing)

        if not playing:
            return

        pos = self._player.get_time() / 1000.0
        dur = self._player.get_length() / 1000.0
        if pos < 0:
            pos = 0.0
        self._current_played_seconds = pos
        self._media_player.set_position(pos, dur)
        if self._current_screen == "now_playing":
            self._now_playing.set_position(pos, dur)

        self._bass_adapter.set_position(pos * 1000.0)

        if (config.AUTO_NEXT_ENABLED
                and dur > 0
                and pos >= dur - config.AUTO_NEXT_THRESHOLD
                and not self._auto_next_triggered):
            self._auto_next_triggered = True
            self._send_feedback_finished()
            self._play_next(1)

    # ------------------------------------------------------------------ #
    def toggle_state(self) -> None:
        self._is_expanded = not self._is_expanded
        target = 1.0 if self._is_expanded else 0.0

        if not self._is_expanded:
            self._current_screen = "panel"
            self._search_screen.deactivate()
            self._set_screen_target_height("panel")
        elif self._current_track is not None:
            self._player_position_timer.start()

        self._sync_widgets()
        self._start_spring(target)
        self._start_stagger()

    def _sync_widgets(self) -> None:
        collapsed = not self._is_expanded
        has_track = self._current_track is not None

        for w in self._widgets:
            name = getattr(w, "name", "")
            if name in ("clock", "pulse"):
                if collapsed:
                    w.activate()
                else:
                    w.deactivate()
            elif name == "expanded":
                if collapsed:
                    w.deactivate()
                else:
                    w.activate()
            else:
                w.activate()

        if collapsed and has_track:
            self._eq_bars.activate()
        else:
            self._eq_bars.deactivate()

        if config.WEATHER_ENABLED:
            self._weather.activate()
        else:
            self._weather.deactivate()

    # ------------------------------------------------------------------ #
    def notify(self, text: str,
               duration_ms: int = config.NOTIFICATION_DEFAULT_DURATION) -> None:
        self._was_expanded_before_notification = self._is_expanded
        self._notification.set_text(text)
        self._notification_active = True

        if not self._is_expanded:
            self._is_expanded = True
            self._sync_widgets()
            self._start_spring(1.0)

        self._notification_animation.stop()
        self._notification_animation.setStartValue(self._notification_progress)
        self._notification_animation.setEndValue(1.0)
        self._notification_animation.start()

        self._notification_timer.stop()
        self._notification_timer.start(duration_ms)

    def _hide_notification(self) -> None:
        if not self._notification_active:
            return
        self._notification_active = False
        self._notification_timer.stop()

        self._notification_animation.stop()
        self._notification_animation.setStartValue(self._notification_progress)
        self._notification_animation.setEndValue(0.0)
        self._notification_animation.start()

        if not self._was_expanded_before_notification:
            self._is_expanded = False
            self._sync_widgets()
            self._start_spring(0.0)