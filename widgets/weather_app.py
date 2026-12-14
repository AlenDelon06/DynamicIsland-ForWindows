"""
Экран погоды (app2): крупная температура, большая анимированная иконка,
«Ощущается как …», описание, дуга восхода/заката, карточки параметров,
компас. Фон меняет цвет по коду погоды и времени суток + частицы.
"""

import math
import random
import time
from datetime import datetime

from PyQt6.QtCore import QRectF, Qt, QPointF, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPainterPath,
    QLinearGradient, QRadialGradient
)

from .base import IslandWidget
from .weather_icon import draw_weather_icon
import config


_WMO_DESC = {
    0: "Ясно", 1: "Преимущественно ясно", 2: "Переменная облачность",
    3: "Пасмурно", 45: "Туман", 48: "Изморозь",
    51: "Морось", 53: "Морось", 55: "Морось",
    61: "Дождь", 63: "Дождь", 65: "Сильный дождь",
    71: "Снег", 73: "Снег", 75: "Сильный снег",
    80: "Ливень", 81: "Ливень", 82: "Сильный ливень",
    95: "Гроза", 96: "Гроза с градом", 99: "Гроза с градом",
}


def _out_back(t: float) -> float:
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * (t - 1.0) ** 3 + c1 * (t - 1.0) ** 2


def _lerp_color(c1, c2, t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


class WeatherApp(IslandWidget):
    name = "weather_app"

    def __init__(self):
        super().__init__()
        self._owner = None
        self._data: dict | None = None
        self._t0 = time.monotonic()

        self._big_font = QFont(config.CLOCK_FONT_FAMILY, 44, QFont.Weight.Bold)
        self._desc_font = QFont(config.CLOCK_FONT_FAMILY, 13, QFont.Weight.Normal)
        self._feels_font = QFont(config.CLOCK_FONT_FAMILY, 12, QFont.Weight.DemiBold)
        self._label_font = QFont(config.CLOCK_FONT_FAMILY, 10, QFont.Weight.Normal)
        self._value_font = QFont(config.CLOCK_FONT_FAMILY, 13, QFont.Weight.DemiBold)
        self._small_font = QFont(config.CLOCK_FONT_FAMILY, 9, QFont.Weight.Normal)

        self._anim_timer = QTimer()
        self._anim_timer.setInterval(config.WEATHER_ICON_TICK_MS)
        self._anim_timer.timeout.connect(self._tick_anim)

        # --- фон: цвет по погоде + времени суток ---
        self._bg_top_current = (10, 10, 12)
        self._bg_bottom_current = (20, 20, 24)
        self._bg_top_target = (10, 10, 12)
        self._bg_bottom_target = (20, 20, 24)
        self._bg_last_code: int | None = None
        self._bg_last_period: str | None = None

        # --- частицы ---
        self._particles: list[dict] = []
        self._spawn_acc = 0.0
        self._flash_t = 0.0     # для грозы
        self._rng = random.Random()

    def set_owner(self, owner) -> None:
        self._owner = owner
        if config.WEATHER_ICON_ANIM_ENABLED:
            self._anim_timer.start()

    def set_data(self, data: dict | None) -> None:
        self._data = data
        if data is not None:
            self._compute_bg_targets()
        if self._owner is not None:
            self._owner.update()

    # ------------------------------------------------------------------ #
    @staticmethod
    def _local(cp: float, index: int) -> float:
        if cp >= 1.0:
            return 1.0
        start = index * config.WEATHER_APP_STAGGER_DELAY
        span = config.WEATHER_APP_STAGGER_SPAN
        t = (cp - start) / span
        return max(0.0, min(1.0, t))

    # ------------------------------------------------------------------ #
    #  Фон: цвет по коду + времени суток                                 #
    # ------------------------------------------------------------------ #
    def _current_period(self) -> str:
        h = datetime.now().hour
        if config.WEATHER_BG_MORNING_START <= h < config.WEATHER_BG_DAY_START:
            return "morning"
        if config.WEATHER_BG_DAY_START <= h < config.WEATHER_BG_EVENING_START:
            return "day"
        if config.WEATHER_BG_EVENING_START <= h < config.WEATHER_BG_NIGHT_START:
            return "evening"
        return "night"

    def _compute_bg_targets(self) -> None:
        if self._data is None:
            return
        code = int(self._data.get("code", 3))
        period = self._current_period()

        # если ничего не изменилось — не трогаем
        if code == self._bg_last_code and period == self._bg_last_period:
            return
        self._bg_last_code = code
        self._bg_last_period = period

        top, bottom = config.WEATHER_BG_BY_CODE.get(
            code, ((140, 150, 170), (90, 100, 120))
        )
        mult = config.WEATHER_BG_TIME.get(period, (1.0, 1.0, 1.0))

        def apply(c):
            return (
                max(0, min(255, int(c[0] * mult[0]))),
                max(0, min(255, int(c[1] * mult[1]))),
                max(0, min(255, int(c[2] * mult[2]))),
            )

        self._bg_top_target = apply(top)
        self._bg_bottom_target = apply(bottom)

    def _tick_anim(self) -> None:
        # плавный переход цвета фона
        k = config.WEATHER_BG_LERP
        self._bg_top_current = _lerp_color(
            self._bg_top_current, self._bg_top_target, k
        )
        self._bg_bottom_current = _lerp_color(
            self._bg_bottom_current, self._bg_bottom_target, k
        )

        # частицы
        if self._data is not None:
            dt = config.WEATHER_ICON_TICK_MS / 1000.0
            self._update_particles(dt)

        if self._owner is not None and self._owner.isVisible():
            self._owner.update()

    # ------------------------------------------------------------------ #
    #  Частицы                                                            #
    # ------------------------------------------------------------------ #
    def _particle_kind(self, code: int) -> str | None:
        if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
            return "rain"
        if code in (71, 73, 75, 77, 85, 86):
            return "snow"
        if code in (95, 96, 99):
            return "storm"
        if code == 0:
            return "sun"
        if code in (1, 2):
            return "spark"
        if code in (45, 48):
            return "fog"
        return "cloud"

    def _spawn_particle(self, kind: str, rect: QRectF) -> dict:
        rng = self._rng
        x = rng.uniform(rect.left(), rect.right())
        if kind == "rain":
            return {
                "kind": "rain",
                "x": x, "y": rect.top() - 10,
                "vx": rng.uniform(-15, 15),
                "vy": rng.uniform(280, 420),
                "life": 0.0, "max_life": 2.0,
                "size": rng.uniform(1.0, 1.8),
                "alpha": rng.uniform(120, 200),
            }
        if kind == "snow":
            return {
                "kind": "snow",
                "x": x, "y": rect.top() - 10,
                "vx": rng.uniform(-30, 30),
                "vy": rng.uniform(40, 90),
                "life": 0.0, "max_life": 8.0,
                "size": rng.uniform(1.5, 2.8),
                "alpha": rng.uniform(150, 230),
                "phase": rng.uniform(0, 6.28),
            }
        if kind == "storm":
            # в грозу — те же капли, но крупнее и реже
            return {
                "kind": "rain",
                "x": x, "y": rect.top() - 10,
                "vx": rng.uniform(-30, 30),
                "vy": rng.uniform(400, 550),
                "life": 0.0, "max_life": 1.5,
                "size": rng.uniform(1.5, 2.5),
                "alpha": rng.uniform(160, 220),
            }
        if kind == "sun":
            return {
                "kind": "glow",
                "x": x, "y": rng.uniform(rect.top(), rect.bottom()),
                "vx": rng.uniform(-8, 8),
                "vy": rng.uniform(-8, 8),
                "life": 0.0, "max_life": 6.0,
                "size": rng.uniform(20, 50),
                "alpha": rng.uniform(20, 45),
            }
        if kind == "spark":
            return {
                "kind": "glow",
                "x": x, "y": rng.uniform(rect.top(), rect.bottom()),
                "vx": rng.uniform(-5, 5),
                "vy": rng.uniform(-5, 5),
                "life": 0.0, "max_life": 5.0,
                "size": rng.uniform(8, 20),
                "alpha": rng.uniform(15, 35),
            }
        if kind == "fog":
            return {
                "kind": "glow",
                "x": rng.uniform(rect.left(), rect.right()),
                "y": rng.uniform(rect.top(), rect.bottom()),
                "vx": rng.uniform(10, 30),
                "vy": 0.0,
                "life": 0.0, "max_life": 8.0,
                "size": rng.uniform(40, 90),
                "alpha": rng.uniform(10, 25),
            }
        # cloud
        return {
            "kind": "glow",
            "x": rng.uniform(rect.left(), rect.right()),
            "y": rng.uniform(rect.top(), rect.bottom()),
            "vx": rng.uniform(5, 15),
            "vy": rng.uniform(-3, 3),
            "life": 0.0, "max_life": 7.0,
            "size": rng.uniform(30, 60),
            "alpha": rng.uniform(10, 25),
        }

    def _update_particles(self, dt: float) -> None:
        if self._data is None:
            return
        code = int(self._data.get("code", 3))
        kind = self._particle_kind(code)
        rect = QRectF(0, 0, 440, 415)  # примерно; обновится в draw

        # частота спавна
        spawn_rate = {
            "rain": 60, "snow": 20, "storm": 40,
            "sun": 2, "spark": 3, "fog": 2, "cloud": 2,
        }.get(kind or "cloud", 2)

        self._spawn_acc += spawn_rate * dt
        max_particles = {
            "rain": 60, "snow": 40, "storm": 50,
            "sun": 8, "spark": 12, "fog": 6, "cloud": 8,
        }.get(kind or "cloud", 8)

        while self._spawn_acc >= 1.0:
            self._spawn_acc -= 1.0
            if len(self._particles) < max_particles:
                self._particles.append(self._spawn_particle(kind or "cloud", rect))

        # грозовые вспышки
        if kind == "storm":
            if self._flash_t > 0:
                self._flash_t = max(0.0, self._flash_t - dt)
            elif self._rng.random() < 0.005:
                self._flash_t = 0.12

        # обновление
        alive = []
        for p in self._particles:
            p["life"] += dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            if p["life"] < p["max_life"]:
                alive.append(p)
        self._particles = alive

    def _draw_particles(self, painter: QPainter, rect: QRectF,
                        code: int, alpha: float) -> None:
        kind = self._particle_kind(code)
        if kind is None:
            return

        for p in self._particles:
            life_k = p["life"] / max(0.001, p["max_life"])
            fade = 1.0 - life_k
            if fade <= 0:
                continue

            if p["kind"] == "rain":
                col = QColor(180, 210, 255, int(p["alpha"] * fade * alpha))
                painter.setPen(QPen(col, p["size"]))
                painter.drawLine(
                    QPointF(p["x"], p["y"]),
                    QPointF(p["x"] - p["vx"] * 0.01, p["y"] - p["vy"] * 0.01),
                )
            elif p["kind"] == "snow":
                col = QColor(255, 255, 255, int(p["alpha"] * fade * alpha))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(col))
                painter.drawEllipse(
                    QPointF(p["x"], p["y"]), p["size"], p["size"]
                )
            elif p["kind"] == "glow":
                # мягкое пятно
                col = QColor(255, 255, 255, int(p["alpha"] * fade * alpha))
                grad = QRadialGradient(QPointF(p["x"], p["y"]), p["size"])
                grad.setColorAt(0.0, col)
                grad.setColorAt(1.0, QColor(255, 255, 255, 0))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(grad))
                painter.drawEllipse(
                    QPointF(p["x"], p["y"]), p["size"], p["size"]
                )

        # вспышка грозы
        if kind == "storm" and self._flash_t > 0:
            flash_alpha = int(120 * (self._flash_t / 0.12) * alpha)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(220, 230, 255, flash_alpha))
            painter.drawRect(rect)

    # ------------------------------------------------------------------ #
    def draw(self, painter: QPainter, rect: QRectF, alpha: float,
             content_progress: float = 1.0) -> None:
        if alpha <= 0.0 or self._data is None:
            return
        a = max(0.0, min(1.0, alpha))
        if int(a * 255) <= 0:
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        d = self._data
        ai = int(a * 255)
        pad = config.WEATHER_APP_PADDING
        x = rect.left() + pad
        y = rect.top() + pad
        w = rect.width() - 2 * pad
        cp = content_progress
        code = int(d.get("code", 3))

        # --- фон: градиент из текущих цветов ---
        bg_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        bt = self._bg_top_current
        bb = self._bg_bottom_current
        bg_grad.setColorAt(0.0, QColor(bt[0], bt[1], bt[2], int(ai * 0.55 * cp)))
        bg_grad.setColorAt(1.0, QColor(bb[0], bb[1], bb[2], int(ai * 0.55 * cp)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(bg_grad))
        painter.drawRoundedRect(rect, config.CORNER_RADIUS, config.CORNER_RADIUS)

        # --- частицы поверх фона ---
        painter.save()
        painter.setClipRect(rect)
        self._draw_particles(painter, rect, code, a * cp)
        painter.restore()

        # --- большая иконка справа (scale-in) ---
        t_icon = self._local(cp, 0)
        if t_icon > 0.0:
            icon_size = config.WEATHER_APP_ICON_SIZE
            icon_x = x + w - icon_size
            icon_y = y + 4
            icon_rect = QRectF(icon_x, icon_y, icon_size, icon_size)

            scale = config.WEATHER_APP_ICON_SCALE_FROM + \
                (1.0 - config.WEATHER_APP_ICON_SCALE_FROM) * _out_back(t_icon)
            c = icon_rect.center()
            sc_w = icon_rect.width() * scale
            sc_h = icon_rect.height() * scale
            sc_rect = QRectF(c.x() - sc_w / 2, c.y() - sc_h / 2, sc_w, sc_h)

            t = time.monotonic() - self._t0
            draw_weather_icon(painter, sc_rect, code,
                              a * t_icon, t, detail=True)

        # --- крупная температура ---
        painter.setFont(self._big_font)
        fm_big = painter.fontMetrics()
        th = fm_big.height()

        t_temp = self._local(cp, 1)
        if t_temp > 0.0:
            slide = (1.0 - t_temp) * config.WEATHER_APP_SLIDE_PX
            painter.save()
            painter.translate(0, slide)
            temp_text = f"{d['temp']:.0f}°"
            ty = y + fm_big.ascent()

            temp_path = QPainterPath()
            temp_path.addText(x, ty, self._big_font, temp_text)
            temp_grad = QLinearGradient(x, y, x, y + th)
            temp_grad.setColorAt(0.0, QColor(255, 255, 255, int(ai * t_temp)))
            temp_grad.setColorAt(1.0, QColor(220, 230, 255, int(ai * t_temp)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(temp_grad))
            painter.drawPath(temp_path)
            painter.restore()

        # --- описание ---
        t_desc = self._local(cp, 2)
        if t_desc > 0.0:
            slide = (1.0 - t_desc) * config.WEATHER_APP_SLIDE_PX
            painter.save()
            painter.translate(0, slide)
            painter.setFont(self._desc_font)
            desc = _WMO_DESC.get(code, "Погода")
            painter.setPen(QColor(*config.WEATHER_APP_SECONDARY,
                                  int(ai * t_desc)))
            painter.drawText(
                QRectF(x, y + th + 2, w - config.WEATHER_APP_ICON_SIZE - 12, 20),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                desc,
            )
            painter.restore()

        # --- «Ощущается как …» ---
        t_feels = self._local(cp, 3)
        feels_y = y + th + 26
        if t_feels > 0.0:
            slide = (1.0 - t_feels) * config.WEATHER_APP_SLIDE_PX
            painter.save()
            painter.translate(0, slide)
            self._draw_feels_like(painter, x, feels_y, d, a * t_feels)
            painter.restore()

        # --- дуга восхода/заката ---
        t_arc = self._local(cp, 4)
        sun_y = feels_y + 30
        if t_arc > 0.0:
            slide = (1.0 - t_arc) * config.WEATHER_APP_SLIDE_PX
            painter.save()
            painter.translate(0, slide)
            self._draw_sun_arc(painter, x, sun_y, w, 44, d, a * t_arc)
            painter.restore()

        # --- сетка параметров ---
        grid_y = sun_y + 60
        cell_w = (w - config.WEATHER_APP_ROW_GAP) / 2.0
        cell_h = 60

        params = [
            ("Влажность", f"{d['humidity']:.0f}%",
             config.WEATHER_COLOR_HUMIDITY, "drop"),
            ("Облачность", f"{d.get('cloud_cover', 0):.0f}%",
             config.WEATHER_COLOR_APPARENT, "cloud"),
            ("Давление", f"{d['pressure']:.0f} гПа",
             config.WEATHER_COLOR_PRESSURE, "pressure"),
            ("Ветер", f"{d['wind_speed']:.0f} км/ч",
             config.WEATHER_COLOR_WIND, "wind"),
        ]

        for i, (label, value, color, icon_kind) in enumerate(params):
            t_card = self._local(cp, 5 + i)
            if t_card <= 0.0:
                continue
            col = i % 2
            row = i // 2
            cx = x + col * (cell_w + config.WEATHER_APP_ROW_GAP)
            cy = grid_y + row * (cell_h + 8)
            slide = (1.0 - t_card) * config.WEATHER_APP_SLIDE_PX
            painter.save()
            painter.translate(0, slide)
            self._draw_param_card(painter, cx, cy, cell_w, cell_h,
                                  label, value, color, icon_kind, a * t_card)
            painter.restore()

        # --- компас ---
        t_comp = self._local(cp, 9)
        compass_y = grid_y + 2 * (cell_h + 8) + 6
        if t_comp > 0.0:
            slide = (1.0 - t_comp) * config.WEATHER_APP_SLIDE_PX
            painter.save()
            painter.translate(0, slide)
            self._draw_compass_card(painter, x, compass_y, w, 58, d, a * t_comp)
            painter.restore()

    # ------------------------------------------------------------------ #
    def _draw_feels_like(self, painter, x, y, d, a) -> None:
        ai = int(a * 255)
        color = config.WEATHER_COLOR_APPARENT
        self._draw_param_icon(painter, x + 6, y + 10, color, "thermo", a)
        painter.setFont(self._feels_font)
        text = f"Ощущается как {d['apparent_temp']:.0f}°"
        painter.setPen(QColor(color[0], color[1], color[2], ai))
        painter.drawText(QRectF(x + 20, y, 240, 20),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         text)

    # ------------------------------------------------------------------ #
    def _draw_param_card(self, painter, x, y, w, h, label, value,
                         color, icon_kind, a) -> None:
        ai = int(a * 255)
        grad = QLinearGradient(x, y, x, y + h)
        grad.setColorAt(0.0, QColor(*config.WEATHER_APP_CARD_TOP, int(ai * 0.95)))
        grad.setColorAt(1.0, QColor(*config.WEATHER_APP_CARD_BOTTOM, int(ai * 0.95)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawRoundedRect(QRectF(x, y, w, h),
                                config.WEATHER_APP_CARD_RADIUS,
                                config.WEATHER_APP_CARD_RADIUS)

        painter.setBrush(QBrush(QColor(color[0], color[1], color[2], ai)))
        painter.drawRoundedRect(QRectF(x, y + 10, 3, h - 20), 1.5, 1.5)

        icon_x = x + 14
        icon_y = y + h / 2.0
        self._draw_param_icon(painter, icon_x, icon_y, color, icon_kind, a)

        text_x = x + 38
        painter.setFont(self._label_font)
        painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
        painter.drawText(QRectF(text_x, y + 8, w - 46, 16),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         label)

        painter.setFont(self._value_font)
        painter.setPen(QColor(*config.WEATHER_APP_TEXT, ai))
        painter.drawText(QRectF(text_x, y + 26, w - 46, 22),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         value)

    # ------------------------------------------------------------------ #
    def _draw_param_icon(self, painter, cx, cy, color, kind, a) -> None:
        ai = int(a * 255)
        c = QColor(color[0], color[1], color[2], ai)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(c))

        if kind == "drop":
            path = QPainterPath()
            path.moveTo(cx, cy - 8)
            path.cubicTo(cx - 6, cy - 1, cx - 6, cy + 4, cx, cy + 6)
            path.cubicTo(cx + 6, cy + 4, cx + 6, cy - 1, cx, cy - 8)
            painter.drawPath(path)
        elif kind == "thermo":
            painter.drawRoundedRect(QRectF(cx - 2, cy - 8, 4, 10), 2, 2)
            painter.drawEllipse(QPointF(cx, cy + 5), 4, 4)
            painter.setBrush(QBrush(QColor(255, 255, 255, ai)))
            painter.drawEllipse(QPointF(cx, cy + 5), 2, 2)
        elif kind == "pressure":
            path = QPainterPath()
            path.moveTo(cx, cy - 9)
            path.lineTo(cx + 6, cy - 2)
            path.lineTo(cx + 2, cy - 2)
            path.lineTo(cx + 2, cy + 8)
            path.lineTo(cx - 2, cy + 8)
            path.lineTo(cx - 2, cy - 2)
            path.lineTo(cx - 6, cy - 2)
            path.closeSubpath()
            painter.drawPath(path)
        elif kind == "cloud":
            path = QPainterPath()
            path.addEllipse(QPointF(cx - 4, cy + 2), 4, 4)
            path.addEllipse(QPointF(cx + 1, cy - 2), 5, 5)
            path.addEllipse(QPointF(cx + 5, cy + 2), 4, 4)
            path.addRect(QRectF(cx - 4, cy + 1, 9, 4))
            painter.drawPath(path)
        elif kind == "wind":
            pen = QPen(c, max(1.4, 1.6))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            for dy in (-5, 0, 5):
                path = QPainterPath()
                path.moveTo(cx - 7, cy + dy)
                path.cubicTo(cx - 3, cy + dy - 2,
                             cx + 3, cy + dy + 2,
                             cx + 7, cy + dy)
                painter.drawPath(path)

    # ------------------------------------------------------------------ #
    def _draw_sun_arc(self, painter, x, y, w, h, d, a) -> None:
        ai = int(a * 255)
        sunrise = d.get("sunrise")
        sunset = d.get("sunset")

        arc_rect = QRectF(x, y, w, h * 2)
        grad = QLinearGradient(x, y, x + w, y)
        grad.setColorAt(0.0, QColor(*config.WEATHER_COLOR_SUNRISE, ai))
        grad.setColorAt(0.5, QColor(255, 220, 100, ai))
        grad.setColorAt(1.0, QColor(*config.WEATHER_COLOR_SUNSET, ai))

        pen = QPen(QBrush(grad), 2.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawArc(arc_rect, 0, 180 * 16)

        if not sunrise or not sunset:
            return

        try:
            t_rise = datetime.fromisoformat(sunrise).timestamp()
            t_set = datetime.fromisoformat(sunset).timestamp()
            now = datetime.now().timestamp()
            span = max(1.0, t_set - t_rise)
            progress = max(0.0, min(1.0, (now - t_rise) / span))
        except Exception:
            progress = 0.5

        ang = math.pi * (1.0 - progress)
        cx = x + w / 2.0 + math.cos(ang) * (w / 2.0)
        cy = y + h - math.sin(ang) * h * 0.9

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 220, 100, int(ai * 0.35))))
        painter.drawEllipse(QPointF(cx, cy), 9.0, 9.0)
        painter.setBrush(QBrush(QColor(255, 220, 100, ai)))
        painter.drawEllipse(QPointF(cx, cy), 4.5, 4.5)

        painter.setFont(self._small_font)
        painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
        try:
            rise_str = datetime.fromisoformat(sunrise).strftime("%H:%M")
            set_str = datetime.fromisoformat(sunset).strftime("%H:%M")
        except Exception:
            rise_str, set_str = "--:--", "--:--"
        painter.drawText(QRectF(x, y + h - 4, w / 2, 16),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         f"↑ {rise_str}")
        painter.drawText(QRectF(x + w / 2, y + h - 4, w / 2, 16),
                         Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                         f"↓ {set_str}")

    # ------------------------------------------------------------------ #
    def _draw_compass_card(self, painter, x, y, w, h, d, a) -> None:
        ai = int(a * 255)
        grad = QLinearGradient(x, y, x, y + h)
        grad.setColorAt(0.0, QColor(*config.WEATHER_APP_CARD_TOP, int(ai * 0.95)))
        grad.setColorAt(1.0, QColor(*config.WEATHER_APP_CARD_BOTTOM, int(ai * 0.95)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(grad))
        painter.drawRoundedRect(QRectF(x, y, w, h),
                                config.WEATHER_APP_CARD_RADIUS,
                                config.WEATHER_APP_CARD_RADIUS)

        cx = x + 34
        cy = y + h / 2.0
        r = 18

        painter.setPen(QPen(QColor(*config.WEATHER_APP_SECONDARY, int(ai * 0.4)), 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), r, r)

        painter.setFont(self._small_font)
        for label, dx, dy, col in (
            ("С", 0, -r - 4, QColor(255, 99, 132, ai)),
            ("В", r + 4, 0, QColor(*config.WEATHER_APP_SECONDARY, ai)),
            ("Ю", 0, r + 4, QColor(*config.WEATHER_APP_SECONDARY, ai)),
            ("З", -r - 4, 0, QColor(*config.WEATHER_APP_SECONDARY, ai)),
        ):
            painter.setPen(col)
            painter.drawText(QRectF(cx + dx - 5, cy + dy - 6, 10, 12),
                             Qt.AlignmentFlag.AlignCenter, label)

        wind_deg = d["wind_dir"]
        ang = math.radians(wind_deg - 90)
        ax = cx + math.cos(ang) * r * 0.8
        ay = cy + math.sin(ang) * r * 0.8
        bx = cx - math.cos(ang) * r * 0.3
        by = cy - math.sin(ang) * r * 0.3

        wind_col = QColor(*config.WEATHER_COLOR_WIND, ai)
        pen = QPen(wind_col, 2.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPointF(bx, by), QPointF(ax, ay))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(wind_col))
        painter.drawEllipse(QPointF(ax, ay), 3.0, 3.0)

        painter.setFont(self._label_font)
        painter.setPen(QColor(*config.WEATHER_APP_SECONDARY, ai))
        painter.drawText(QRectF(x + 68, y + 10, w - 76, 16),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         "Ветер")

        dirs = ["С", "СВ", "В", "ЮВ", "Ю", "ЮЗ", "З", "СЗ"]
        dir_label = dirs[int((wind_deg % 360) / 45) % 8]
        painter.setFont(self._value_font)
        painter.setPen(QColor(*config.WEATHER_APP_TEXT, ai))
        painter.drawText(QRectF(x + 68, y + 30, w - 76, 22),
                         Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         f"{dir_label}, {d['wind_speed']:.0f} км/ч")