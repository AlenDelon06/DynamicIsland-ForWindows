"""Общие утилиты для текста."""


def ellipsize(text: str, fm, max_w: float) -> str:
    """Обрезает текст с «…», если не влезает в max_w."""
    if fm.horizontalAdvance(text) <= max_w:
        return text
    t = text
    while t and fm.horizontalAdvance(t + "…") > max_w:
        t = t[:-1]
    return t + "…"