# build_exe.py
import os
import shutil
import subprocess
import sys
from pathlib import Path

APP_NAME = "DynamicIsland"
ENTRY = "main.py"
ICON = "icon.ico"

ROOT = Path(__file__).parent.resolve()
DIST = ROOT / "dist"
BUILD = ROOT / "build"

# 🔴 КРИТИЧНО: без этих hidden-import PyInstaller пропустит ленивые зависимости
# (soundcard, keyboard, pydub, vlc импортируются в try/лениво — PyInstaller их не видит)
HIDDEN_IMPORTS = [
    "vlc",                    # python-vlc (island.py: import vlc в try)
    "yandex_music",           # media_service.py
    "requests",               # cover_loader, download_manager, weather_service
    "pydub",                  # bass_analyzer.py (ленивый import)
    "numpy",                  # bass_analyzer, audio_analyzer
    "soundcard",              # audio_analyzer.py (ленивый import в _check_audio)
    "keyboard",               # hotkeys.py (import в try)
    "psutil",                 # expanded_panel.py (import в try)
    "lotus_lamp",             # lamp_control.py (import в try)
    "PyQt6.QtCore",           # явно, на всякий случай
    "PyQt6.QtGui",
    "PyQt6.QtWidgets",
]

# Пакеты с data-файлами — collect-all
COLLECT_ALL = [
    "lotus_lamp",             # может иметь конфиги/данные
    "yandex_music",           # может иметь json-схемы
]


def find_vlc() -> Path | None:
    candidates = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "VideoLAN" / "VLC",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "VideoLAN" / "VLC",
    ]
    for p in candidates:
        if (p / "libvlc.dll").exists():
            return p
    return None


def clean():
    for p in (DIST, BUILD):
        if p.exists():
            shutil.rmtree(p)
    spec = ROOT / f"{APP_NAME}.spec"
    if spec.exists():
        spec.unlink()
    print("[clean] готово")


def build():
    vlc_path = find_vlc()
    if vlc_path is None:
        print("[error] VLC не найден. Установи VLC 64-bit.")
        sys.exit(1)
    print(f"[build] VLC: {vlc_path}")

    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",           # без консоли
        "--name", APP_NAME,
        "--onedir",             # 🔴 onedir надёжнее для VLC и DLL [citation:3][citation:5]
        "--collect-all", "PyQt6",
        # 🔴 VLC: libvlc.dll + libvlccore.dll + вся папка plugins — без plugins видео/аудио не декодируется [citation:2][citation:4]
        "--add-binary", f"{vlc_path / 'libvlc.dll'};.",
        "--add-binary", f"{vlc_path / 'libvlccore.dll'};.",
        "--add-data", f"{vlc_path / 'plugins'};plugins",
    ]

    # hidden-imports
    for m in HIDDEN_IMPORTS:
        args += ["--hidden-import", m]

    # collect-all для пакетов с данными
    for m in COLLECT_ALL:
        args += ["--collect-all", m]

    # 🔴 ffmpeg/ffprobe — bass_analyzer ищет их РЯДОМ С EXE (_ROOT / "ffmpeg.exe")
    # Без них анализ баса упадёт на чужом ПК
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        p = ROOT / name
        if p.exists():
            args += ["--add-binary", f"{p};."]
            print(f"[build] + {name} ({p.stat().st_size / 1024 / 1024:.0f} MB)")
        else:
            print(f"[warn] НЕТ {name} — bass_curve не будет работать на другом ПК!")

    if Path(ICON).exists():
        args += ["--icon", ICON]

   

    args.append(ENTRY)

    print("[build] запуск PyInstaller...")
    subprocess.check_call(args)

    # Проверка: всё ли на месте
    must = [
        DIST / APP_NAME / f"{APP_NAME}.exe",
        DIST / APP_NAME / "libvlc.dll",
        DIST / APP_NAME / "libvlccore.dll",
        DIST / APP_NAME / "plugins",
        DIST / APP_NAME / "ffmpeg.exe",
        DIST / APP_NAME / "ffprobe.exe",
    ]
    print("\n[build] проверка ключевых файлов:")
    for p in must:
        print(f"  {'OK  ' if p.exists() else 'MISS'} {p}")

    if any(not p.exists() for p in must):
        print("\n[!] Некоторые файлы отсутствуют — на другом ПК могут быть проблемы.")
    else:
        print("\n[✓] Всё на месте. Запускай build_installer.py")


if __name__ == "__main__":
    clean()
    build()