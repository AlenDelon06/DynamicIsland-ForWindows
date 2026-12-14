"""
Панель развёрнутого состояния: часы, дата, CPU/RAM слева,
блок управления RGB-лентой справа (32 круга цветов, вертикальный
слайдер яркости, кнопки Вкл / Party / Выкл, точка соединения).
"""

import colorsys

from PyQt6.QtCore import QTimer, QTime, QDate, QRectF, Qt
from PyQt6.QtGui import QPainter, QColor, QFont, QBrush, QPen

try:
    import psutil
    _PSUTIL_OK = True
except ImportError:
    _PSUTIL_OK = False

from .base import IslandWidget
import config


def _make_colors(n: int = 32) -> list[tuple[int, int, int]]:
    out = []
    for i in range(n):
        h = i / n
        r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
        out.append((int(r * 255), int(g * 255), int(b * 255)))
    return out


LAMP_COLORS = _make_colors(31) + [(255, 255, 255)]


class ExpandedPanel(IslandWidget):
    name = "expanded"

    def __init__(self):
        super().__init__()
        self._now = QTime.currentTime()
        self._date = QDate.currentDate()
        self._cpu = 0.0
        self._ram = 0.0
        self._owner = None

        self._clock_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.PANEL_CLOCK_FONT_SIZE,
            self._weight(config.PANEL_CLOCK_FONT_WEIGHT),
        )
        self._date_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.PANEL_DATE_FONT_SIZE,
            self._weight(config.PANEL_DATE_FONT_WEIGHT),
        )
        self._label_font = QFont(
            config.CLOCK_FONT_FAMILY,
            config.BAR_LABEL_FONT_SIZE,
            QFont.Weight.Normal,
        )
        self._small_font = QFont(
            config.CLOCK_FONT_FAMILY, 8, QFont.Weight.Normal,
        )

        self._timer = QTimer()
        self._timer.setInterval(config.PANEL_REFRESH_INTERVAL)
        self._timer.timeout.connect(self._tick)

        self._active_color_idx = -1
        self._brightness = 100
        self._party_on = False
        self._lamp_on = True
        self._connected = False
        self._brightness_dragging = False

        self._color_rects: list[tuple[int, QRectF]] = []
        self._slider_track_rect: QRectF | None = None
        self._on_rect: QRectF | None = None
        self._party_rect: QRectF | None = None
        self._off_rect: QRectF | None = None
        self._lamp_rect: QRectF | None = None

    def set_owner(self, owner) -> None:
        self._owner = owner

    def activate(self) -> None:
        super().activate()
        self._now = QTime.currentTime()
        self._date = QDate.currentDate()
        self._update_metrics()
        self._timer.start()

    def deactivate(self) -> None:
        super().deactivate()
        self._timer.stop()

    def _tick(self) -> None:
        self._now = QTime.currentTime()
        self._date = QDate.currentDate()
        self._update_metrics()
        if self._owner is not None:
            self._owner.update()

    def _update_metrics(self) -> None:
        if not _PSUTIL_OK:
            return
        try:
            self._cpu = psutil.cpu_percent(interval=None)
            self._ram = psutil.virtual_memory().percent
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    def set_party_state(self, on: bool) -> None:
        self._party_on = on
        if on:
            self._lamp_on = True
        if self._owner is not None:
            self._owner.update()

    def set_lamp_on(self, on: bool) -> None:
        self._lamp_on = on
        if self._owner is not None:
            self._owner.update()

    def set_connected(self, on: bool) -> None:
        if on != self._connected:
            self._connected = on
            if self._owner is not None:
                self._owner.update()

    def set_active_color(self, rgb: tuple[int, int, int] | None) -> None:
        if rgb is None:
            self._active_color_idx = -1
        else:
            idx = -1
            for i, c in enumerate(LAMP_COLORS):
                if c == rgb:
                    idx = i
                    break
            self._active_color_idx = idx
        if self._owner is not None:
            self._owner.update()

    def set_brightness(self, value: int) -> None:
        self._brightness = max(0, min(100, value))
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

        left_w = rect.width() * 0.55
        left_rect = QRectF(rect.left(), rect.top(), left_w, rect.height())
        right_rect = QRectF(rect.left() + left_w, rect.top(),
                            rect.width() - left_w, rect.height())

        self._draw_time_block(painter, left_rect, a, content_progress)
        self._draw_lamp_block(painter, right_rect, a, content_progress)

    # ------------------------------------------------------------------ #
    def _draw_time_block(self, painter: QPainter, rect: QRectF,
                         a: float, cp: float) -> None:
        t_clock = self._stagger_local(cp, 0)
        t_date = self._stagger_local(cp, 1)
        t_cpu = self._stagger_local(cp, 2)
        t_ram = self._stagger_local(cp, 3)

        clock_text = self._now.toString(config.CLOCK_FORMAT)
        clock_y = rect.top() + config.PANEL_PADDING_TOP

        painter.setFont(self._clock_font)
        fm_c = painter.fontMetrics()
        cw = fm_c.horizontalAdvance(clock_text)
        ch = fm_c.height()
        cx = rect.left() + (rect.width() - cw) / 2.0
        cy = clock_y + fm_c.ascent()

        if t_clock > 0:
            slide = (1.0 - t_clock) * config.STAGGER_SLIDE_PX
            r, g, b = config.PANEL_TEXT_COLOR
            painter.setPen(QColor(r, g, b, int(a * t_clock * 255)))
            painter.drawText(
                QRectF(cx, cy - fm_c.ascent() + slide, cw, ch),
                Qt.AlignmentFlag.AlignLeft, clock_text,
            )

        date_text = self._date.toString(config.PANEL_DATE_FORMAT)
        date_y = clock_y + ch + config.PANEL_CLOCK_DATE_GAP

        painter.setFont(self._date_font)
        fm_d = painter.fontMetrics()
        dw = fm_d.horizontalAdvance(date_text)
        dx = rect.left() + (rect.width() - dw) / 2.0
        dy = date_y + fm_d.ascent()

        if t_date > 0:
            slide = (1.0 - t_date) * config.STAGGER_SLIDE_PX
            sr, sg, sb = config.PANEL_SECONDARY_COLOR
            painter.setPen(QColor(sr, sg, sb, int(a * t_date * 255)))
            painter.drawText(
                QRectF(dx, dy - fm_d.ascent() + slide, dw, fm_d.height()),
                Qt.AlignmentFlag.AlignLeft, date_text,
            )

        bars_top = date_y + fm_d.height() + config.PANEL_DATE_BARS_GAP
        bar_w = rect.width() * config.BAR_WIDTH_RATIO
        bar_x = rect.left() + (rect.width() - bar_w) / 2.0

        if t_cpu > 0:
            slide = (1.0 - t_cpu) * config.STAGGER_SLIDE_PX
            self._draw_bar_row(painter, bar_x, bars_top + slide, bar_w,
                               "CPU", self._cpu, a * t_cpu)
        row_h = config.BAR_HEIGHT + config.BAR_ROW_GAP
        if t_ram > 0:
            slide = (1.0 - t_ram) * config.STAGGER_SLIDE_PX
            self._draw_bar_row(
                painter, bar_x,
                bars_top + row_h + config.BAR_LABEL_FONT_SIZE + 8 + slide,
                bar_w, "RAM", self._ram, a * t_ram,
            )

    # ------------------------------------------------------------------ #
    def _draw_lamp_block(self, painter: QPainter, rect: QRectF,
                         a: float, cp: float) -> None:
        ai = int(a * 255)
        t_lamp = self._stagger_local(cp, 4)
        if t_lamp <= 0:
            return

        slide = (1.0 - t_lamp) * config.STAGGER_SLIDE_PX
        painter.save()
        painter.translate(0, slide)

        pad = 8
        inner = QRectF(rect.left() + pad, rect.top() + pad,
                       rect.width() - 2 * pad, rect.height() - 2 * pad)
        self._lamp_rect = inner

        # точка соединения в правом верхнем углу блока
        dot_r = 3.0
        dot_x = inner.right() - dot_r * 2 - 1
        dot_y = inner.top() + 1
        if self._connected:
            dot_col = QColor(60, 220, 80, ai)
        else:
            dot_col = QColor(150, 150, 150, ai)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(dot_col))
        painter.drawEllipse(QRectF(dot_x, dot_y, dot_r * 2, dot_r * 2))

        # --- сетка 8×4 ---
        n = len(LAMP_COLORS)
        cols = 8
        rows = (n + cols - 1) // cols

        gap = 3.0
        circle = min(14.0, (inner.width() - (cols - 1) * gap) / cols)
        total_w = cols * circle + (cols - 1) * gap
        start_x = inner.left() + (inner.width() - total_w) / 2.0
        start_y = inner.top() + 8

        self._color_rects = []
        for i, rgb in enumerate(LAMP_COLORS):
            row = i // cols
            col = i % cols
            cx = start_x + col * (circle + gap)
            cy = start_y + row * (circle + gap)
            r = QRectF(cx, cy, circle, circle)
            self._color_rects.append((i, r))

            active = (i == self._active_color_idx) and not self._party_on
            border = 1.6 if active else 0.6

            painter.setPen(QPen(QColor(255, 255, 255,
                                       int((230 if active else 70) * a)),
                                border))
            painter.setBrush(QBrush(QColor(rgb[0], rgb[1], rgb[2],
                                          int(255 * a * t_lamp))))
            painter.drawEllipse(r)

        # --- вертикальный слайдер ---
        colors_bottom = start_y + rows * (circle + gap) + 4

        slider_h = inner.bottom() - colors_bottom - 60
        if slider_h < 40:
            slider_h = 40

        slider_w = 6.0
        slider_x = inner.left() + inner.width() / 2.0 - slider_w / 2.0
        slider_y = colors_bottom

        track_rect = QRectF(slider_x, slider_y, slider_w, slider_h)
        self._slider_track_rect = track_rect

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, int(30 * a))))
        painter.drawRoundedRect(track_rect, slider_w / 2.0, slider_w / 2.0)

        fill_frac = self._brightness / 100.0
        fill_h = slider_h * fill_frac
        fill_rect = QRectF(slider_x, slider_y + slider_h - fill_h,
                           slider_w, fill_h)
        painter.setBrush(QBrush(QColor(255, 255, 255,
                                      int(200 * a * t_lamp))))
        painter.drawRoundedRect(fill_rect, slider_w / 2.0, slider_w / 2.0)

        thumb_r = 6.0
        thumb_cy = slider_y + slider_h - fill_h
        thumb_rect = QRectF(slider_x + slider_w / 2.0 - thumb_r,
                            thumb_cy - thumb_r,
                            thumb_r * 2, thumb_r * 2)
        painter.setBrush(QBrush(QColor(255, 255, 255, int(255 * a))))
        painter.drawEllipse(thumb_rect)

        painter.setFont(self._small_font)
        painter.setPen(QColor(*config.PANEL_SECONDARY_COLOR, ai))
        painter.drawText(
            QRectF(inner.left(), slider_y + slider_h + 2,
                   inner.width(), 12),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._brightness}%",
        )

        # --- три кнопки: Вкл / Party / Выкл ---
        btn_y = slider_y + slider_h + 18
        btn_h = 20.0
        btn_gap = 4.0
        btn_w = (inner.width() - 2 * btn_gap) / 3.0

        on_rect = QRectF(inner.left(), btn_y, btn_w, btn_h)
        party_rect = QRectF(inner.left() + btn_w + btn_gap, btn_y,
                            btn_w, btn_h)
        off_rect = QRectF(inner.left() + 2 * (btn_w + btn_gap), btn_y,
                          btn_w, btn_h)

        self._on_rect = on_rect
        self._party_rect = party_rect
        self._off_rect = off_rect

        self._draw_button(painter, on_rect, "Вкл", a,
                          active=self._lamp_on and not self._party_on)
        self._draw_button(painter, party_rect, "Party", a,
                          active=self._party_on)
        self._draw_button(painter, off_rect, "Выкл", a,
                          active=not self._lamp_on)

        painter.restore()

    def _draw_button(self, painter: QPainter, r: QRectF, label: str,
                     a: float, active: bool) -> None:
        bg_alpha = 80 if active else 30
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(255, 255, 255, int(bg_alpha * a))))
        painter.drawRoundedRect(r, 5, 5)

        if active:
            col = QColor(60, 220, 80, int(255 * a))
            if label == "Выкл":
                col = QColor(255, 80, 80, int(255 * a))
            painter.setPen(QPen(col, 1.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 5, 5)

        painter.setFont(self._small_font)
        painter.setPen(QColor(*config.PANEL_TEXT_COLOR, int(255 * a)))
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, label)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _stagger_local(cp: float, index: int) -> float:
        if cp >= 1.0:
            return 1.0
        start = min(0.6, index * 0.10)
        span = 0.4
        return max(0.0, min(1.0, (cp - start) / span))

    # ------------------------------------------------------------------ #
    def _draw_bar_row(self, painter: QPainter, x: float, y: float,
                      w: float, label: str, percent: float,
                      alpha: float) -> None:
        ai = int(alpha * 255)

        painter.setFont(self._label_font)
        fm = painter.fontMetrics()
        ly = y + fm.ascent()

        lr, lg, lb = config.BAR_LABEL_COLOR
        painter.setPen(QColor(lr, lg, lb, ai))
        painter.drawText(QRectF(x, ly - fm.ascent(),
                                config.BAR_LABEL_WIDTH, fm.height()),
                         Qt.AlignmentFlag.AlignLeft, label)

        bar_x = x + config.BAR_LABEL_WIDTH
        bar_w = w - config.BAR_LABEL_WIDTH - config.BAR_PERCENT_WIDTH
        bar_y = y + (fm.height() - config.BAR_HEIGHT) / 2.0

        bg = config.BAR_BG_COLOR
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(QColor(bg[0], bg[1], bg[2],
                                      int(bg[3] * alpha))))
        painter.drawRoundedRect(
            QRectF(bar_x, bar_y, bar_w, config.BAR_HEIGHT),
            config.BAR_RADIUS, config.BAR_RADIUS,
        )

        fill_w = max(0.0, min(1.0, percent / 100.0)) * bar_w
        if fill_w > 0.5:
            fc = config.BAR_FILL_COLOR
            painter.setBrush(QBrush(QColor(fc[0], fc[1], fc[2], ai)))
            painter.drawRoundedRect(
                QRectF(bar_x, bar_y, fill_w, config.BAR_HEIGHT),
                config.BAR_RADIUS, config.BAR_RADIUS,
            )

        pct_text = f"{percent:.0f}%"
        fm2 = painter.fontMetrics()
        pw = fm2.horizontalAdvance(pct_text)
        px = bar_x + bar_w + (config.BAR_PERCENT_WIDTH - pw)
        py = y + fm2.ascent()
        painter.setPen(QColor(lr, lg, lb, ai))
        painter.drawText(QRectF(px, py - fm2.ascent(), pw, fm2.height()),
                         Qt.AlignmentFlag.AlignLeft, pct_text)

    # ------------------------------------------------------------------ #
    def on_click(self, x: float, y: float) -> tuple | str | None:
        for idx, r in self._color_rects:
            if r.contains(x, y):
                return ("__lamp_color__", LAMP_COLORS[idx])

        if self._on_rect is not None and self._on_rect.contains(x, y):
            return "__lamp_on__"

        if self._party_rect is not None and self._party_rect.contains(x, y):
            return "__lamp_party__"

        if self._off_rect is not None and self._off_rect.contains(x, y):
            return "__lamp_off__"

        if self._slider_track_rect is not None \
                and self._slider_track_rect.adjusted(-8, 0, 8, 0).contains(x, y):
            self._brightness_dragging = True
            self._update_brightness_from_y(y)
            return ("__lamp_brightness__", self._brightness)

        return None

    def on_drag(self, x: float, y: float) -> bool:
        if self._brightness_dragging:
            self._update_brightness_from_y(y)
            return True
        return False

    def on_release(self) -> None:
        self._brightness_dragging = False

    def is_dragging(self) -> bool:
        return self._brightness_dragging

    def _update_brightness_from_y(self, y: float) -> None:
        if self._slider_track_rect is None:
            return
        r = self._slider_track_rect
        frac = 1.0 - (y - r.top()) / max(1.0, r.height())
        frac = max(0.0, min(1.0, frac))
        self._brightness = int(round(frac * 100))
        if self._owner is not None:
            self._owner.update()

    def get_brightness(self) -> int:
        return self._brightness

    def is_party_on(self) -> bool:
        return self._party_on

    # ------------------------------------------------------------------ #
    @staticmethod
    def _weight(name: str) -> QFont.Weight:
        return {
            "Thin": QFont.Weight.Thin,
            "Light": QFont.Weight.Light,
            "Normal": QFont.Weight.Normal,
            "Medium": QFont.Weight.Medium,
            "DemiBold": QFont.Weight.DemiBold,
            "Bold": QFont.Weight.Bold,
            "Black": QFont.Weight.Black,
        }.get(name, QFont.Weight.Normal)