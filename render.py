"""
Отрисовка поверхности Dynamic Island.

Стекло убрано: теперь это просто чёрная squircle-заливка.
Форма — squircle (суперэллипс), аппроксимированный кубическими Безье.
Экспорт:
    draw_glass(painter, rect, path)   — чёрная поверхность (имя сохранено
                                        для обратной совместимости вызовов)
    build_path(rect, radius)          — QPainterPath формы острова (squircle)
    clear_cache()                     — сбросить кеш
"""

from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QPainterPath
from PyQt6.QtCore import QRectF, Qt

import config


_cache = {
    "path": None, "path_key": None,
}


def clear_cache() -> None:
    for k in _cache:
        _cache[k] = None


# --------------------------------------------------------------------------- #
#  Squircle (суперэллипс) через кубические Безье
# --------------------------------------------------------------------------- #
def _squircle_corner(path: QPainterPath, cx: float, cy: float,
                     r: float, quadrant: int) -> None:
    """
    Добавить один угол squircle при обходе по часовой стрелке.

    cx, cy   — центр углового квадрата
    r        — радиус угла
    quadrant — 0: правый-верх, 1: правый-низ, 2: левый-низ, 3: левый-верх

    Текущая точка пути ДОЛЖНА быть на соответствующей прямой:
        0: (cx, cy - r) = (right-r, top)     →  (cx + r, cy) = (right, top+r)
        1: (cx + r, cy) = (right, bottom-r)  →  (cx, cy + r) = (right-r, bottom)
        2: (cx, cy + r) = (left+r, bottom)   →  (cx - r, cy) = (left, bottom-r)
        3: (cx - r, cy) = (left, top+r)      →  (cx, cy - r) = (left+r, top)
    """
    n = config.SQUIRCLE_EXPONENT
    k = 0.5522847498 * (1.0 + 0.06 * (n - 2.0) / 3.0)

    if quadrant == 0:
        path.cubicTo(cx + r * k, cy - r,
                     cx + r, cy - r * k,
                     cx + r, cy)
    elif quadrant == 1:
        path.cubicTo(cx + r, cy + r * k,
                     cx + r * k, cy + r,
                     cx, cy + r)
    elif quadrant == 2:
        path.cubicTo(cx - r * k, cy + r,
                     cx - r, cy + r * k,
                     cx - r, cy)
    else:
        path.cubicTo(cx - r, cy - r * k,
                     cx - r * k, cy - r,
                     cx, cy - r)


def build_path(rect: QRectF, radius: float | None = None) -> QPainterPath:
    if radius is None:
        radius = config.CORNER_RADIUS

    key = (round(rect.width(), 1), round(rect.height(), 1),
           round(radius, 1), config.SQUIRCLE_EXPONENT)
    if _cache["path"] is not None and _cache["path_key"] == key:
        return _cache["path"]

    r = min(radius, rect.height() / 2.0, rect.width() / 2.0)
    left, top = rect.left(), rect.top()
    right, bottom = rect.right(), rect.bottom()

    path = QPainterPath()
    path.moveTo(left + r, top)
    path.lineTo(right - r, top)
    _squircle_corner(path, right - r, top + r, r, 0)
    path.lineTo(right, bottom - r)
    _squircle_corner(path, right - r, bottom - r, r, 1)
    path.lineTo(left + r, bottom)
    _squircle_corner(path, left + r, bottom - r, r, 2)
    path.lineTo(left, top + r)
    _squircle_corner(path, left + r, top + r, r, 3)
    path.closeSubpath()

    _cache["path"] = path
    _cache["path_key"] = key
    return path


# --------------------------------------------------------------------------- #
#  Публичная отрисовка
# --------------------------------------------------------------------------- #
def draw_glass(painter: QPainter, rect: QRectF,
               path: QPainterPath | None = None) -> None:
    """Чёрная squircle-поверхность (без стекла, градиентов и шума)."""
    if path is None:
        path = build_path(rect)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(QColor(*config.SURFACE_COLOR)))
    painter.drawPath(path)

    
    