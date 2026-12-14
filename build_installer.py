# build_installer.py
import subprocess
import sys
from pathlib import Path

APP_NAME = "DynamicIsland"
APP_DISPLAY = "Dynamic Island"
APP_VERSION = "1.0.0"
APP_PUBLISHER = "YourName"

# 🔴 Сгенерируй ОДИН РАЗ и больше НИКОГДА не меняй.
# Иначе обновления не встанут поверх старой версии (Inno Setup считает
# приложениями с разным AppId разные программы).
APP_GUID = "8F3A2C1D-4B5E-4F6A-9C7D-1E2F3A4B5C6D"

ROOT = Path(__file__).parent.resolve()
DIST_APP = ROOT / "dist" / APP_NAME
ISS_FILE = ROOT / "installer.iss"
OUTPUT_DIR = ROOT / "installer_output"

ISCC_CANDIDATES = [
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
    r"C:\Program Files (x86)\Inno Setup 7\ISCC.exe",
    r"C:\Program Files\Inno Setup 7\ISCC.exe",
    r"C:\Users\Артем\AppData\Local\Programs\Inno Setup 7\ISCC.exe",
]
ISCC = next((p for p in ISCC_CANDIDATES if Path(p).exists()), None)


ISS_TEMPLATE = r'''
#define MyAppName "{app_display}"
#define MyAppVersion "{version}"
#define MyAppPublisher "{publisher}"
#define MyAppExeName "{app_name}.exe"

[Setup]
AppId=@@APPID@@
AppName={{#MyAppName}}
AppVersion={{#MyAppVersion}}
AppPublisher={{#MyAppPublisher}}
DefaultDirName={{autopf}}\{{#MyAppName}}
DefaultGroupName={{#MyAppName}}
DisableProgramGroupPage=yes
OutputDir={output_dir}
OutputBaseFilename={app_name}-{version}-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{{cm:CreateDesktopIcon}}"; GroupDescription: "{{cm:AdditionalIcons}}"; Flags: checkedonce

[InstallDelete]
Type: filesandordirs; Name: "{{app}}\_internal\__pycache__"
Type: filesandordirs; Name: "{{app}}\_internal\widgets\__pycache__"
Type: filesandordirs; Name: "{{app}}\_internal\PyQt6"
Type: filesandordirs; Name: "{{app}}\_internal\plugins"
Type: files; Name: "{{app}}\{{#MyAppExeName}}"
Type: filesandordirs; Name: "{{app}}\plugins"

[Files]
; --- только дистрибутив из PyInstaller ---
; Пользовательские данные (yandex_token.txt, played_history.json,
; liked_tracks.json, covers\, bass_cache\, saved_music\, play_counts.json)
; НЕ упаковываются — создаются на машине пользователя при работе.
Source: "{dist_app}\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{{autoprograms}}\{{#MyAppName}}"; Filename: "{{app}}\{{#MyAppExeName}}"
Name: "{{autodesktop}}\{{#MyAppName}}"; Filename: "{{app}}\{{#MyAppExeName}}"; Tasks: desktopicon

[Run]
Filename: "{{app}}\{{#MyAppExeName}}"; Description: "{{cm:LaunchProgram,{{#StringChange(MyAppName, '&', '&&')}}}}"; Flags: nowait postinstall skipifsilent
'''


def build():
    if not DIST_APP.exists():
        print(f"[error] Сначала собери exe: {DIST_APP} не найден")
        print("Запусти: python build_exe.py")
        sys.exit(1)

    required = [
        DIST_APP / f"{APP_NAME}.exe",
        DIST_APP / "libvlc.dll",
        DIST_APP / "libvlccore.dll",
        DIST_APP / "plugins",
        DIST_APP / "ffmpeg.exe",
        DIST_APP / "ffprobe.exe",
    ]
    missing = [p for p in required if not p.exists()]
    if missing:
        print("[warn] в dist не хватает:")
        for p in missing:
            print(f"  - {p}")
        print("На другом ПК могут быть проблемы. Проверь build_exe.py.")
        ans = input("Продолжить сборку установщика? [y/N]: ").strip().lower()
        if ans != "y":
            sys.exit(1)

    if ISCC is None:
        print("[error] Inno Setup не найден.")
        print("Проверь ISCC_CANDIDATES или установи Inno Setup 6/7:")
        print("  https://jrsoftware.org/isdl.php")
        sys.exit(1)
    print(f"[iss] ISCC: {ISCC}")

    OUTPUT_DIR.mkdir(exist_ok=True)

    iss_content = ISS_TEMPLATE.format(
        app_display=APP_DISPLAY,
        app_name=APP_NAME,
        version=APP_VERSION,
        publisher=APP_PUBLISHER,
        dist_app=DIST_APP,
        root=ROOT,
        output_dir=OUTPUT_DIR,
    )
    # AppId подставляем отдельно, чтобы не путаться с {{ }} в .format
    iss_content = iss_content.replace("@@APPID@@", "{{" + APP_GUID + "}}")

    # 🔴 UTF-8 С BOM — иначе Inno Setup 6/7 не поймёт кириллицу в путях
    # (у тебя путь проекта: C:\внтфьшс_шыдфтв 2ю0\...)
    ISS_FILE.write_text(iss_content, encoding="utf-8-sig")
    print(f"[iss] создан: {ISS_FILE}")

    print("[build] компиляция установщика...")
    subprocess.check_call([ISCC, str(ISS_FILE)])

    setup = OUTPUT_DIR / f"{APP_NAME}-{APP_VERSION}-setup.exe"
    if setup.exists():
        size_mb = setup.stat().st_size / 1024 / 1024
        print(f"\n[done] Установщик: {setup} ({size_mb:.0f} MB)")
    else:
        print(f"\n[warn] установщик не найден: {setup}")
        print("Проверь вывод ISCC выше.")


if __name__ == "__main__":
    build()