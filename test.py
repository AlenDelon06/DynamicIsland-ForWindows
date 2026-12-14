# check_env.py
import importlib, shutil, sys
from pathlib import Path

mods = ["PyQt6", "PyInstaller", "vlc", "yandex_music", "requests",
        "pydub", "numpy", "soundcard", "keyboard", "psutil", "lotus_lamp"]
for m in mods:
    try:
        mod = importlib.import_module(m)
        v = getattr(mod, "__version__", "?")
        print(f"[OK]   {m} {v}")
    except Exception as e:
        print(f"[MISS] {m}: {e}")

print("\n[ffmpeg]")
for name in ("ffmpeg.exe", "ffprobe.exe"):
    p = Path(__file__).parent / name
    print(f"  {name}: {'есть' if p.exists() else 'НЕТ'} ({p})")
    w = shutil.which(name)
    print(f"    в PATH: {w or 'нет'}")

print("\n[VLC]")
for base in (r"C:\Program Files\VideoLAN\VLC",
             r"C:\Program Files (x86)\VideoLAN\VLC"):
    p = Path(base) / "libvlc.dll"
    print(f"  {p}: {'есть' if p.exists() else 'НЕТ'}")

print("\n[Inno Setup ISCC]")
for p in (r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
          r"C:\Program Files\Inno Setup 6\ISCC.exe"):
    print(f"  {p}: {'есть' if Path(p).exists() else 'НЕТ'}")

print(f"\nPython: {sys.version}")
print(f"Exe: {sys.executable}")