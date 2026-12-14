"""
Базовый класс для всех виджетов Dynamic Island.
"""

from PyQt6.QtGui import QPainter, QFont
from PyQt6.QtCore import QRectF


class IslandWidget:
    name: str = "widget"
    _active: bool = False

    def __init__(self):
        self._active = False

    def activate(self) -> None:
        self._active = True

    def deactivate(self) -> None:
        self._active = False

    @property
    def is_active(self) -> bool:
        return self._active

    def draw(self, painter: QPainter, rect: QRectF, alpha: float) -> None:
        raise NotImplementedError

    def on_progress(self, t: float) -> None:
        pass

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} active={self._active}>"


def qfont_weight(name: str) -> QFont.Weight:
    """Общий маппинг строкового веса в QFont.Weight."""
    return {
        "Thin": QFont.Weight.Thin,
        "Light": QFont.Weight.Light,
        "Normal": QFont.Weight.Normal,
        "Medium": QFont.Weight.Medium,
        "DemiBold": QFont.Weight.DemiBold,
        "Bold": QFont.Weight.Bold,
        "Black": QFont.Weight.Black,
    }.get(name, QFont.Weight.Normal)