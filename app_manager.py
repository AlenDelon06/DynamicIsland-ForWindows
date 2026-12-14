"""
Менеджер приложений: сканирование .lnk из меню Пуск,
хранение в apps.json, запуск по имени, ручное добавление.
"""

import os
import json
import subprocess
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
APPS_FILE = BASE_DIR / "apps.json"


# ---------- загрузка / сохранение ----------

def load_apps() -> dict[str, str]:
    if not APPS_FILE.exists():
        return {}
    try:
        with open(APPS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            if isinstance(data, dict):
                return data
            return {}
    except (json.JSONDecodeError, OSError) as e:
        print(f"Не удалось прочитать apps.json ({e}). Создаю новую базу.")
        return {}


def save_apps(apps: dict[str, str]) -> None:
    APPS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(APPS_FILE, "w", encoding="utf-8") as file:
        json.dump(apps, file, ensure_ascii=False, indent=4)


# ---------- сканирование ----------

def scan_apps() -> dict[str, str]:
    print("\nИщу программы в меню Пуск...")

    script = r'''
$roots = @(
    "$env:ProgramData\Microsoft\Windows\Start Menu\Programs",
    "$env:APPDATA\Microsoft\Windows\Start Menu\Programs"
)

$shell = New-Object -ComObject WScript.Shell
$result = @()

foreach ($root in $roots) {
    if (Test-Path $root) {
        Get-ChildItem -Path $root -Filter *.lnk -Recurse -ErrorAction SilentlyContinue |
        ForEach-Object {
            try {
                $shortcut = $shell.CreateShortcut($_.FullName)
                $target = $shortcut.TargetPath

                if ($target -and (Test-Path $target) -and
                    $target.ToLower().EndsWith(".exe")) {
                    $result += [PSCustomObject]@{
                        name = $_.BaseName;
                        path = $target
                    };
                }
            }
            catch {}
        };
    }
}

$result | ConvertTo-Json -Compress
'''

    try:
        process = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy", "Bypass",
                "-Command", script
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60
        )
        if process.returncode != 0:
            print("Ошибка поиска:", process.stderr)
            return {}

        output = process.stdout.strip()
        if not output:
            return {}

        data = json.loads(output)
        if isinstance(data, dict):
            data = [data]

        found = {}

        for app in data:
            name = app.get("name")
            path = app.get("path")

            if name and path and os.path.isfile(path):
                found[name] = path

        return found

    except Exception as error:
        print("Ошибка сканирования:", error)
        return {}


# ---------- неинтерактивное слияние ----------

def scan_and_merge() -> tuple[int, int]:
    """
    Сканирует меню Пуск и добавляет все новые приложения в apps.json.
    Возвращает (добавлено, всего).
    """
    found = scan_apps()
    apps = load_apps()
    seen = set(apps.values())
    added = 0
    for name, path in found.items():
        if path not in seen:
            apps[name.lower()] = path
            seen.add(path)
            added += 1
    if added:
        save_apps(apps)
    return added, len(apps)


# ---------- открытие ----------

def open_app(name: str) -> bool:
    """
    Открывает приложение по имени.
    Точное совпадение → частичное → ничего.
    """
    apps = load_apps()
    if not apps:
        print("apps.json пуст — сначала добавь программы.")
        return False

    name = name.lower().strip()
    if not name:
        return False

    if name in apps:
        return _launch(name, apps[name])

    for app_name, path in apps.items():
        if name in app_name.lower():
            return _launch(app_name, path)

    print(f"Программа «{name}» не найдена.")
    return False


def _launch(name: str, path: str) -> bool:
    if not os.path.isfile(path):
        print(f"Файл не найден: {path}")
        return False
    try:
        os.startfile(path)
        print(f"Открываю {name}")
        return True
    except OSError as e:
        print(f"Не удалось открыть {name}: {e}")
        return False


# ---------- ручное добавление / удаление ----------

def resolve_shortcut(path: str) -> str | None:
    """
    Если path — .lnk, резолвит в целевой .exe через PowerShell.
    Если .exe — возвращает как есть.
    Возвращает None, если не удалось.
    """
    p = Path(path)
    if not p.exists():
        return None
    if p.suffix.lower() == ".exe":
        return str(p)
    if p.suffix.lower() != ".lnk":
        return None

    script = (
        f"$s = (New-Object -ComObject WScript.Shell).CreateShortcut('{path}');"
        f"Write-Output $s.TargetPath"
    )
    try:
        process = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", script],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=10,
        )
        target = process.stdout.strip()
        if target and os.path.isfile(target) and target.lower().endswith(".exe"):
            return target
    except Exception as e:
        print(f"[resolve_shortcut] ошибка: {e}")
    return None


def add_app_path(path: str) -> tuple[bool, str]:
    """
    Добавляет приложение по пути к .exe или .lnk.
    Возвращает (успех, имя_или_сообщение).
    """
    target = resolve_shortcut(path)
    if not target:
        return False, "Не удалось определить .exe (нужен .exe или .lnk)"

    name = Path(target).stem.lower()
    apps = load_apps()

    if name in apps:
        return False, f"«{name}» уже есть в списке"

    apps[name] = target
    save_apps(apps)
    return True, name


def remove_app(name: str) -> bool:
    apps = load_apps()
    name = name.lower().strip()
    if name not in apps:
        return False
    del apps[name]
    save_apps(apps)
    return True


# ---------- CLI (опционально) ----------

if __name__ == "__main__":
    while True:
        print("\n========== APP MANAGER ==========")
        print("1. Найти программы и добавить все")
        print("2. Показать сохранённые программы")
        print("3. Выйти")

        choice = input("\nВыбери действие: ").strip()

        if choice == "1":
            added, total = scan_and_merge()
            print(f"\nДобавлено: {added}, всего: {total}")
        elif choice == "2":
            apps = load_apps()
            if not apps:
                print("Список пуст.")
            else:
                for name, path in apps.items():
                    print(f"{name} -> {path}")
        elif choice == "3":
            break
        else:
            print("Неверный номер.")