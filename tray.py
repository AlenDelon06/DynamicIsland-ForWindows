"""
Иконка в системном трее для Dynamic Island.
"""

from PyQt6.QtWidgets import QSystemTrayIcon, QMenu, QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QBrush
from PyQt6.QtCore import Qt, QRectF

import config


def _make_icon() -> QIcon:
    size = config.TRAY_ICON_SIZE
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)

    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    bg = config.TRAY_ICON_BG
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(*bg)))
    p.drawEllipse(QRectF(0, 0, size, size))

    r, g, b = config.TRAY_ICON_COLOR
    margin = size * 0.22
    p.setBrush(QBrush(QColor(r, g, b, 255)))
    p.drawEllipse(QRectF(margin, margin,
                         size - 2 * margin, size - 2 * margin))
    p.end()

    return QIcon(pm)


class IslandTray:
    def __init__(self, island):
        self._island = island
        self._visible = True

        self._tray = QSystemTrayIcon(_make_icon())
        self._tray.setToolTip(config.TRAY_TOOLTIP)

        menu = QMenu()

        self._action_toggle = menu.addAction("Скрыть")
        self._action_toggle.triggered.connect(self.toggle_visibility)

        menu.addSeparator()

        action_reset = menu.addAction("Сбросить историю волны")
        action_reset.triggered.connect(self._reset_wave_history)

        menu.addSeparator()

        action_quit = menu.addAction("Выход")
        action_quit.triggered.connect(self._quit)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._on_activated)
        self._tray.show()

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_visibility()

    def toggle_visibility(self) -> None:
        self._visible = not self._visible
        if self._visible:
            self._island.show()
            self._action_toggle.setText("Скрыть")
        else:
            self._island.hide()
            self._action_toggle.setText("Показать")

    def _reset_wave_history(self) -> None:
        if hasattr(self._island, "reset_wave_history"):
            self._island.reset_wave_history()

    def _quit(self) -> None:
        self._tray.hide()
        QApplication.quit()