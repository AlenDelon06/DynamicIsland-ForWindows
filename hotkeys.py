"""
Глобальные горячие клавиши для Dynamic Island.
"""

try:
    import keyboard
    _KEYBOARD_OK = True
except ImportError:
    _KEYBOARD_OK = False

import config


class HotkeyManager:
    def __init__(self, toggle_callback):
        self._toggle_callback = toggle_callback
        self._registered = False

    def register(self) -> None:
        if not config.HOTKEY_ENABLED or not _KEYBOARD_OK:
            return
        try:
            keyboard.add_hotkey(config.HOTKEY_TOGGLE, self._toggle_callback)
            self._registered = True
        except Exception as e:
            print(f"[hotkeys] не удалось зарегистрировать {config.HOTKEY_TOGGLE}: {e}")

    def unregister(self) -> None:
        if not self._registered or not _KEYBOARD_OK:
            return
        try:
            keyboard.remove_hotkey(config.HOTKEY_TOGGLE)
        except Exception:
            pass
        self._registered = False