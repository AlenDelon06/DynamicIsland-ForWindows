"""Извлечение доминирующего цвета обложки + утилиты тонирования."""

from PyQt6.QtGui import QPixmap, QColor, QImage
from PyQt6.QtCore import Qt

DEFAULT_ACCENT = (10, 132, 255)


def dominant_color(pixmap: QPixmap | None,
                   fallback: tuple[int, int, int] = DEFAULT_ACCENT
                   ) -> tuple[int, int, int]:
    """Самый насыщенный пиксель обложки. Если всё серое — fallback."""
    if pixmap is None or pixmap.isNull():
        return fallback
    try:
        small = pixmap.scaled(
            32, 32,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        img = small.toImage().convertToFormat(QImage.Format.Format_RGB32)

        best = None
        best_sat = -1
        for y in range(img.height()):
            for x in range(img.width()):
                rgb = img.pixel(x, y)
                r = (rgb >> 16) & 0xFF
                g = (rgb >> 8) & 0xFF
                b = rgb & 0xFF
                c = QColor(r, g, b)
                h, s, v, _ = c.getHsv()
                if s > best_sat:
                    best_sat = s
                    best = (r, g, b)

        print(f"[dominant] best={best}, sat={best_sat}")
        if best is None or best_sat < 20:
            print(f"[dominant] fallback → {fallback}")
            return fallback
        return best
    except Exception as e:
        print(f"[dominant] error: {e}")
        return fallback


def ensure_visible(color: tuple[int, int, int],
                   min_luma: int = 120) -> tuple[int, int, int]:
    """Поднимает V в HSV, сохраняя оттенок. Совсем серый → DEFAULT_ACCENT."""
    r, g, b = color
    c = QColor(r, g, b)
    h, s, v, _ = c.getHsv()
    print(f"[ensure] in={color}, H={h}, S={s}, V={v}")

    if s < 10:
        print(f"[ensure] grey → {DEFAULT_ACCENT}")
        return DEFAULT_ACCENT

    if v >= min_luma:
        return color

    c.setHsv(h, s, min_luma)
    out = (c.red(), c.green(), c.blue())
    print(f"[ensure] bright → {out}")
    return out


def boost(color: tuple[int, int, int], factor: float = 1.15
          ) -> tuple[int, int, int]:
    r, g, b = color
    return (
        min(255, int(r * factor)),
        min(255, int(g * factor)),
        min(255, int(b * factor)),
    )


def mix(c1: tuple[int, int, int], c2: tuple[int, int, int],
        t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )