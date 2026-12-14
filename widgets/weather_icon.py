"""
Общая отрисовка анимированной иконки погоды по WMO-коду.
Используется и в свёрнутом виджете (мелкая), и на экране погоды (крупная).
Параметр detail=True добавляет glow/тени для крупного размера.
"""

import math

from PyQt6.QtCore import QRectF, Qt, QPointF
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath


_SUN = QColor(255, 204, 0)
_SUN_RAY = QColor(255, 179, 0)
_CLOUD = QColor(200, 210, 225)
_CLOUD_DARK = QColor(150, 165, 190)
_RAIN = QColor(80, 170, 255)
_SNOW = QColor(235, 245, 255)
_FOG = QColor(180, 190, 205)
_LIGHTNING = QColor(255, 220, 60)


def _with_alpha(color: QColor, a: float) -> QColor:
    c = QColor(color)
    c.setAlpha(int(a * 255))
    return c


def draw_weather_icon(painter: QPainter, r: QRectF, code: int,
                      alpha: float, t: float, detail: bool = False) -> None:
    """t — время в секундах (monotonic), для анимации."""
    if alpha <= 0.0:
        return
    cx = r.center().x()
    cy = r.center().y()
    s = r.width() * 0.30

    sun = _with_alpha(_SUN, alpha)
    sun_ray = _with_alpha(_SUN_RAY, alpha)
    cloud = _with_alpha(_CLOUD, alpha)
    cloud_dark = _with_alpha(_CLOUD_DARK, alpha)
    rain = _with_alpha(_RAIN, alpha)
    snow = _with_alpha(_SNOW, alpha)
    fog = _with_alpha(_FOG, alpha)
    lightning = _with_alpha(_LIGHTNING, alpha)

    if detail:
        _glow(painter, cx, cy, s, code, alpha)

    if code == 0:
        _sun(painter, cx, cy, s, sun, sun_ray, t)
    elif code == 1:
        _sun(painter, cx - s * 0.30, cy - s * 0.30, s * 0.72, sun, sun_ray, t)
        _cloud(painter, cx + s * 0.10, cy + s * 0.15, s * 1.0, cloud, detail)
    elif code == 2:
        _sun(painter, cx - s * 0.35, cy - s * 0.35, s * 0.62, sun, sun_ray, t)
        _cloud(painter, cx + s * 0.05, cy + s * 0.10, s * 1.05, cloud, detail)
    elif code == 3:
        _cloud(painter, cx, cy, s * 1.15, cloud, detail)
    elif code in (45, 48):
        _fog(painter, cx, cy, s * 1.1, fog, t)
    elif code in (51, 53, 55, 56, 57):
        _cloud(painter, cx, cy - s * 0.20, s * 1.0, cloud, detail)
        _drizzle(painter, cx, cy + s * 0.55, s, rain)
    elif code in (61, 63, 65, 66, 67):
        _cloud(painter, cx, cy - s * 0.20, s * 1.0, cloud, detail)
        _rain(painter, cx, cy + s * 0.55, s, rain, t, detail)
    elif code in (71, 73, 75, 77):
        _cloud(painter, cx, cy - s * 0.20, s * 1.0, cloud, detail)
        _snow(painter, cx, cy + s * 0.55, s, snow, t, detail)
    elif code in (80, 81, 82):
        _cloud(painter, cx, cy - s * 0.20, s * 1.05, cloud_dark, detail)
        _rain(painter, cx, cy + s * 0.55, s * 1.05, rain, t, detail)
    elif code in (85, 86):
        _cloud(painter, cx, cy - s * 0.20, s * 1.05, cloud_dark, detail)
        _snow(painter, cx, cy + s * 0.55, s * 1.05, snow, t, detail)
    elif code in (95, 96, 99):
        _cloud(painter, cx, cy - s * 0.25, s * 1.05, cloud_dark, detail)
        _bolt(painter, cx, cy + s * 0.35, s, lightning, detail)
    else:
        _cloud(painter, cx, cy, s * 1.1, cloud, detail)


# --------------------------------------------------------------------------- #
def _glow(painter, cx, cy, s, code, alpha) -> None:
    """Мягкое цветное свечение за иконкой (только detail)."""
    if code in (0, 1, 2):
        col = QColor(255, 204, 0, int(alpha * 40))
    elif code in (3, 45, 48):
        col = QColor(180, 190, 205, int(alpha * 30))
    elif code in (61, 63, 65, 80, 81, 82, 51, 53, 55):
        col = QColor(80, 170, 255, int(alpha * 35))
    elif code in (71, 73, 75, 85, 86):
        col = QColor(235, 245, 255, int(alpha * 35))
    elif code in (95, 96, 99):
        col = QColor(255, 220, 60, int(alpha * 35))
    else:
        col = QColor(200, 210, 225, int(alpha * 30))

    painter.setPen(Qt.PenStyle.NoPen)
    for i in range(3, 0, -1):
        rad = s * (1.4 + i * 0.25)
        c = QColor(col)
        c.setAlpha(int(col.alpha() / (i + 1)))
        painter.setBrush(QBrush(c))
        painter.drawEllipse(QPointF(cx, cy), rad, rad)


# --------------------------------------------------------------------------- #
def _sun(painter, cx, cy, s, color, ray_color, t) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))
    painter.drawEllipse(QPointF(cx, cy), s * 0.48, s * 0.48)

    rot = (t % 20.0) / 20.0
    base_ang = rot * 2.0 * math.pi

    pen = QPen(ray_color, max(1.2, s * 0.18))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for i in range(8):
        ang = base_ang + i * math.pi / 4.0
        r1 = s * 0.68
        r2 = s * 0.95
        painter.drawLine(
            QPointF(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
            QPointF(cx + math.cos(ang) * r2, cy + math.sin(ang) * r2),
        )


def _cloud(painter, cx, cy, s, color, detail=False) -> None:
    path = QPainterPath()
    path.addEllipse(QPointF(cx - s * 0.42, cy + s * 0.05), s * 0.38, s * 0.38)
    path.addEllipse(QPointF(cx - s * 0.05, cy - s * 0.20), s * 0.50, s * 0.50)
    path.addEllipse(QPointF(cx + s * 0.42, cy + s * 0.05), s * 0.38, s * 0.38)
    path.addRect(QRectF(cx - s * 0.45, cy + s * 0.02, s * 0.90, s * 0.38))

    if detail:
        # тень под облаком
        shadow = QColor(0, 0, 0, int(color.alpha() * 0.25))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(shadow))
        painter.drawPath(path.translated(0, s * 0.10))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))
    painter.drawPath(path)


def _drizzle(painter, cx, cy, s, color) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))
    for dx in (-s * 0.45, 0.0, s * 0.45):
        painter.drawEllipse(QPointF(cx + dx, cy + s * 0.10), s * 0.09, s * 0.09)


def _rain(painter, cx, cy, s, color, t, detail=False) -> None:
    phase = (t * 1000.0 % 1200.0) / 1200.0
    pen = QPen(color, max(1.2, s * 0.16))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for i, dx in enumerate((-s * 0.45, 0.0, s * 0.45)):
        local = (phase + i * 0.3) % 1.0
        fy = cy + s * 0.05 + local * s * 0.40
        painter.drawLine(
            QPointF(cx + dx, fy),
            QPointF(cx + dx - s * 0.12, fy + s * 0.30),
        )
        if detail:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor(255, 255, 255, int(color.alpha() * 0.6))))
            painter.drawEllipse(QPointF(cx + dx - s * 0.04, fy + s * 0.06),
                                s * 0.03, s * 0.03)
            painter.setPen(pen)


def _snow(painter, cx, cy, s, color, t, detail=False) -> None:
    rot = (t % 8.0) / 8.0
    base_ang = rot * 2.0 * math.pi

    pen = QPen(color, max(1.0, s * 0.12))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    for dx in (-s * 0.45, 0.0, s * 0.45):
        sx = cx + dx
        sy = cy + s * 0.22
        for i in range(3):
            ang = base_ang + i * math.pi / 3.0
            ddx = math.cos(ang) * s * 0.18
            ddy = math.sin(ang) * s * 0.18
            painter.drawLine(
                QPointF(sx - ddx, sy - ddy),
                QPointF(sx + ddx, sy + ddy),
            )


def _fog(painter, cx, cy, s, color, t) -> None:
    phase = (t * 1000.0 % 4000.0) / 4000.0
    base_phase = phase * 2.0 * math.pi

    amp = s * 0.12
    k = 2.6
    x_start = cx - s * 0.85
    x_end = cx + s * 0.85
    step = max(1.0, s * 0.12)

    pen = QPen(color, max(1.2, s * 0.16))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)

    for i, dy in enumerate((-s * 0.40, 0.0, s * 0.40)):
        line_phase = base_phase + i * 1.3
        path = QPainterPath()
        x = x_start
        first = True
        while x <= x_end:
            y = cy + dy + amp * math.sin(k * (x - cx) / s + line_phase)
            if first:
                path.moveTo(x, y)
                first = False
            else:
                path.lineTo(x, y)
            x += step
        painter.drawPath(path)


def _bolt(painter, cx, cy, s, color, detail=False) -> None:
    path = QPainterPath()
    path.moveTo(cx + s * 0.05, cy - s * 0.10)
    path.lineTo(cx - s * 0.25, cy + s * 0.35)
    path.lineTo(cx + s * 0.05, cy + s * 0.30)
    path.lineTo(cx - s * 0.10, cy + s * 0.75)
    path.lineTo(cx + s * 0.30, cy + s * 0.20)
    path.lineTo(cx + s * 0.02, cy + s * 0.22)
    path.closeSubpath()

    if detail:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 220, 60, int(color.alpha() * 0.4))))
        painter.drawPath(path.translated(0, 1.5))

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(color))
    painter.drawPath(path)