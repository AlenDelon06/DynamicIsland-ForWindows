"""
Экран поиска: capsule-поле, строки с разделителями, stagger.
Поиск асинхронный: set_on_search(cb) где cb(query, on_result).
"""

from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QBrush, QFont

from .base import IslandWidget
from .text_utils import ellipsize
import config


class SearchScreen(IslandWidget):
    name = "search"

    def __init__(self):
        super().__init__()
        self._text = ""
        self._results: list[dict] = []
        self._on_pick = None
        self._on_search = None
        self._hover_index = -1

        self._search_gen = 0
        self._last_query = ""

        self._input_font = QFont(
            config.CLOCK_FONT_FAMILY, config.SEARCH_INPUT_FONT_SIZE,
            QFont.Weight.Normal,
        )
        self._result_font = QFont(
            config.CLOCK_FONT_FAMILY, config.SEARCH_RESULT_FONT_SIZE,
            QFont.Weight.Normal,
        )

        self._row_rects: list[QRectF] = []

        self._cursor_visible = True
        self._cursor_timer = QTimer()
        self._cursor_timer.setInterval(config.SEARCH_CURSOR_BLINK_MS)
        self._cursor_timer.timeout.connect(self._blink_cursor)

        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(config.SEARCH_DEBOUNCE_MS)
        self._debounce.timeout.connect(self._do_search)

        self._owner = None

    def set_owner(self, owner) -> None:
        self._owner = owner

    def set_on_pick(self, cb):
        self._on_pick = cb

    def set_on_search(self, cb):
        """
        cb(query: str, on_result: callable)
        on_result(results: list[dict]) — вызвать по завершении.
        """
        self._on_search = cb

    # ------------------------------------------------------------------ #
    def activate(self) -> None:
        super().activate()
        self._cursor_timer.start()
        self._cursor_visible = True

    def deactivate(self) -> None:
        super().deactivate()
        self._cursor_timer.stop()
        self._debounce.stop()
        self._search_gen += 1

    def _blink_cursor(self) -> None:
        self._cursor_visible = not self._cursor_visible
        if self._owner is not None:
            self._owner.update()

    # ------------------------------------------------------------------ #
    def handle_key(self, event) -> bool:
        key = event.key()
        text = event.text()

        if key == Qt.Key.Key_Backspace:
            if self._text:
                self._text = self._text[:-1]
                self._debounce.start()
                self._cursor_visible = True
                return True
        elif key == Qt.Key.Key_Delete:
            if self._text:
                self._text = ""
                self._debounce.start()
                self._cursor_visible = True
                return True
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._debounce.stop()
            self._do_search()
            return True
        elif key == Qt.Key.Key_Escape:
            return False
        elif text and text.isprintable():
            self._text += text
            self._debounce.start()
            self._cursor_visible = True
            return True
        return False

    # ------------------------------------------------------------------ #
    def _do_search(self) -> None:
        if not self._on_search:
            return
        query = self._text.strip()
        if not query:
            self._search_gen += 1
            self._last_query = ""
            self._results = []
            self._hover_index = -1
            if self._owner is not None:
                self._owner.update()
            return

        if query == self._last_query and self._results:
            return
        self._last_query = query

        self._search_gen += 1
        gen = self._search_gen

        def on_result(results):
            if gen != self._search_gen:
                return
            self._results = results or []
            self._hover_index = -1
            if self._owner is not None:
                self._owner.update()

        try:
            self._on_search(query, on_result)
        except Exception as e:
            print(f"[search_screen] on_search error: {e}")
            on_result([])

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

        ix = rect.left() + config.SEARCH_INPUT_MARGIN
        iw = (rect.width() - config.SEARCH_INPUT_MARGIN
              - config.SEARCH_INPUT_RIGHT_MARGIN)
        iy = rect.top() + config.MEDIA_TOP_PADDING
        ih = config.SEARCH_INPUT_HEIGHT
        input_rect = QRectF(ix, iy, iw, ih)

        t_input = self._stagger_local(content_progress, 0)
        if t_input <= 0:
            return
        slide = (1.0 - t_input) * config.STAGGER_SLIDE_PX
        input_rect = input_rect.translated(0, slide)

        bg = config.SEARCH_INPUT_BG
        if len(bg) == 4:
            fill = QColor(bg[0], bg[1], bg[2], int(bg[3] * a * t_input))
        else:
            fill = QColor(bg[0], bg[1], bg[2], int(ai * t_input))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(fill))
        painter.drawRoundedRect(input_rect, config.SEARCH_INPUT_RADIUS,
                                config.SEARCH_INPUT_RADIUS)

        painter.setFont(self._input_font)
        fm = painter.fontMetrics()
        pad = 10
        text_x = input_rect.left() + pad

        if self._text:
            r, g, b = config.SEARCH_INPUT_COLOR
            painter.setPen(QColor(r, g, b, int(ai * t_input)))
            painter.drawText(
                QRectF(text_x, input_rect.top(),
                       input_rect.width() - 2 * pad, input_rect.height()),
                Qt.AlignmentFlag.AlignVCenter, self._text,
            )
        else:
            r, g, b = config.SEARCH_INPUT_PLACEHOLDER_COLOR
            painter.setPen(QColor(r, g, b, int(ai * t_input)))
            painter.drawText(
                QRectF(text_x, input_rect.top(),
                       input_rect.width() - 2 * pad, input_rect.height()),
                Qt.AlignmentFlag.AlignVCenter,
                config.SEARCH_INPUT_PLACEHOLDER,
            )

        if self._cursor_visible and t_input > 0.5:
            cw = fm.horizontalAdvance(self._text)
            cx = text_x + cw + 1
            cr, cg, cb = config.SEARCH_CURSOR_COLOR
            painter.setPen(QPen(QColor(cr, cg, cb, ai),
                                config.SEARCH_CURSOR_WIDTH))
            painter.drawLine(int(cx), int(input_rect.top() + 6),
                             int(cx), int(input_rect.bottom() - 6))

        self._row_rects = []
        if not self._results:
            return

        top = input_rect.bottom() + config.SEARCH_RESULTS_TOP_GAP
        row_h = config.SEARCH_RESULT_ROW_HEIGHT
        max_rows = min(len(self._results), config.SEARCH_RESULTS_MAX)

        for i in range(max_rows):
            tr = self._results[i]
            t_row = self._stagger_local(content_progress, 1 + i)
            if t_row <= 0:
                continue
            row_slide = (1.0 - t_row) * config.STAGGER_SLIDE_PX
            row_y = top + i * row_h + row_slide
            row_rect = QRectF(input_rect.left(), row_y,
                              input_rect.width(), row_h)
            self._row_rects.append(row_rect)

            if i == self._hover_index:
                hb = config.SEARCH_RESULT_HOVER_BG
                if len(hb) == 4:
                    hover_fill = QColor(hb[0], hb[1], hb[2],
                                        int(hb[3] * a * t_row))
                else:
                    hover_fill = QColor(hb[0], hb[1], hb[2], int(ai * t_row))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(hover_fill))
                painter.drawRoundedRect(
                    row_rect.adjusted(2, 1, -2, -1), 6, 6
                )

            label = f"{tr['title']} — {tr['artist']}"
            painter.setFont(self._result_font)
            fmr = painter.fontMetrics()
            label = ellipsize(label, fmr, row_rect.width() - 16)
            ty = row_y + fmr.ascent() + (row_h - fmr.height()) / 2.0

            cr, cg, cb = config.SEARCH_RESULT_COLOR
            painter.setPen(QColor(cr, cg, cb, int(ai * t_row)))
            painter.drawText(
                QRectF(row_rect.left() + 10, ty - fmr.ascent(),
                       row_rect.width() - 16, fmr.height()),
                Qt.AlignmentFlag.AlignLeft, label,
            )

            if i < max_rows - 1:
                sr, sg, sb = config.SEARCH_RESULT_SEPARATOR
                painter.setPen(QPen(QColor(sr, sg, sb,
                                           int(0.6 * ai * t_row)), 0.8))
                sep_y = row_y + row_h
                painter.drawLine(
                    int(row_rect.left() + 10), int(sep_y),
                    int(row_rect.right() - 10), int(sep_y),
                )

    @staticmethod
    def _stagger_local(cp: float, index: int) -> float:
        if cp >= 1.0:
            return 1.0
        start = min(0.6, index * 0.08)
        span = 0.4
        return max(0.0, min(1.0, (cp - start) / span))

    # ------------------------------------------------------------------ #
    def on_click(self, x: float, y: float) -> dict | None:
        for i, row in enumerate(self._row_rects):
            if row.contains(x, y):
                if i < len(self._results):
                    return self._results[i]
        return None

    def on_hover(self, x: float, y: float) -> None:
        new = -1
        for i, row in enumerate(self._row_rects):
            if row.contains(x, y):
                new = i
                break
        if new != self._hover_index:
            self._hover_index = new
            if self._owner is not None:
                self._owner.update()

    def get_results(self) -> list[dict]:
        return list(self._results)