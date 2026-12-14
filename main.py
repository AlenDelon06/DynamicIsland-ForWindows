"""
Точка входа Dynamic Island.
"""

import sys
import ctypes

# --- КРИТИЧНО: инициализируем COM как STA для главного потока ДО QApplication ---
# COINIT_APARTMENTTHREADED = 0x2
# Без этого soundcard (MTA) конфликтует с Qt/OLE (STA) → 0x80010106.
try:
    _hr = ctypes.windll.ole32.CoInitializeEx(None, 0x2)
    # 0 = S_OK, 1 = S_FALSE (уже инициализирован), остальное — ошибка
    print(f"[startup] CoInitializeEx(STA) -> 0x{_hr & 0xFFFFFFFF:08X}")
except Exception as e:
    print(f"[startup] CoInitializeEx error: {e}")

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer

from island import DynamicIsland
from tray import IslandTray
from hotkeys import HotkeyManager
from widgets import Clock, PulseDot
from startup_check import check_files, ensure_token


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    status = check_files()
    print(f"[startup] файлы: {status}")

    if not ensure_token():
        print("[startup] токен не задан — медиа-функции недоступны")

    island = DynamicIsland()
    island.register_widget(Clock())
    island.register_widget(PulseDot())
    island.show()

    tray = IslandTray(island)
    hotkeys = HotkeyManager(tray.toggle_visibility)
    hotkeys.register()

    # --- очистка при выходе (через трей / aboutToQuit) ---
    app.aboutToQuit.connect(hotkeys.unregister)
    app.aboutToQuit.connect(island.close)

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())