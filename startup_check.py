"""
Проверка наличия файлов при старте + диалог привязки Яндекс Музыки.

Работает и из исходников, и из PyInstaller-сборки:
    - из исходников _ROOT = папка проекта;
    - из exe _ROOT = папка рядом с exe (не _MEIPASS!),
      чтобы токен и кэш сохранялись между запусками.
"""

import sys
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QDesktopServices, QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox
)

# --- корень: рядом с exe в frozen, иначе папка проекта ---
if getattr(sys, "frozen", False):
    _ROOT = Path(sys.executable).parent
else:
    _ROOT = Path(__file__).parent

_WIDGETS = _ROOT / "widgets"

TOKEN_FILE = _ROOT / "yandex_token.txt"
LIKED_CACHE_WIDGETS = _WIDGETS / "liked_tracks.json"
LIKED_CACHE_ROOT = _ROOT / "liked_tracks.json"
HISTORY_FILE = _ROOT / "played_history.json"
COVERS_DIR = _WIDGETS / "covers" if _WIDGETS.exists() else _ROOT / "covers"

# Публичный client_id веб-версии Яндекс.Музыки.
YANDEX_OAUTH_URL = (
    "https://oauth.yandex.ru/authorize"
    "?response_type=token"
    "&client_id=23cabbbdc6cd418abb4b39c32c41195d"
)


def check_files() -> dict:
    """Возвращает статус файлов проекта (не создаёт ничего)."""
    return {
        "token": TOKEN_FILE.exists() and TOKEN_FILE.stat().st_size > 0,
        "liked_cache": LIKED_CACHE_WIDGETS.exists() or LIKED_CACHE_ROOT.exists(),
        "liked_cache_path": (
            str(LIKED_CACHE_WIDGETS) if LIKED_CACHE_WIDGETS.exists()
            else (str(LIKED_CACHE_ROOT) if LIKED_CACHE_ROOT.exists() else None)
        ),
        "history": HISTORY_FILE.exists(),
        "covers_dir": COVERS_DIR.exists(),
        "covers_count": (
            len(list(COVERS_DIR.glob("*.png"))) if COVERS_DIR.exists() else 0
        ),
    }


def _token_exists() -> bool:
    return TOKEN_FILE.exists() and TOKEN_FILE.stat().st_size > 0


class _TokenDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Яндекс Музыка")
        self.setModal(True)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        title = QLabel("Привязать аккаунт Яндекс Музыки")
        f = QFont()
        f.setPointSize(f.pointSize() + 2)
        f.setBold(True)
        title.setFont(f)
        layout.addWidget(title)

        hint = QLabel(
            "Для работы плеера нужен OAuth-токен Яндекс Музыки.\n"
            "Нажмите «Получить токен», войдите в аккаунт и скопируйте\n"
            "значение параметра access_token из адресной строки."
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Вставьте токен сюда")
        self._edit.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self._edit)

        btn_get = QPushButton("Получить токен в браузере")
        btn_get.clicked.connect(self._open_oauth)
        layout.addWidget(btn_get)

        row = QHBoxLayout()
        btn_skip = QPushButton("Пропустить")
        btn_skip.clicked.connect(self.reject)
        btn_save = QPushButton("Сохранить")
        btn_save.setDefault(True)
        btn_save.clicked.connect(self._save)
        row.addStretch(1)
        row.addWidget(btn_skip)
        row.addWidget(btn_save)
        layout.addLayout(row)

    def _open_oauth(self):
        QDesktopServices.openUrl(QUrl(YANDEX_OAUTH_URL))

    def _save(self):
        token = self._edit.text().strip()
        if not token:
            QMessageBox.warning(self, "Токен", "Поле пустое.")
            return
        try:
            TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_FILE.write_text(token, encoding="utf-8")
        except Exception as e:
            QMessageBox.critical(
                self, "Ошибка", f"Не удалось сохранить токен:\n{e}"
            )
            return
        if len(token) < 30:
            QMessageBox.information(
                self, "Токен",
                "Токен сохранён, но выглядит слишком коротким.\n"
                "Если плеер не работает — проверьте значение."
            )
        self.accept()


def ensure_token(parent=None) -> bool:
    """
    Если токена нет — показывает диалог.
    Возвращает True, если токен есть/сохранён; False, если пользователь пропустил.
    """
    if _token_exists():
        return True

    dlg = _TokenDialog(parent)
    result = dlg.exec()
    return result == QDialog.DialogCode.Accepted and _token_exists()


def show_startup_report(parent=None) -> None:
    """Краткий отчёт о состоянии файлов (для отладки)."""
    st = check_files()
    lines = [
        f"Токен: {'есть' if st['token'] else 'НЕТ'}",
        f"Кэш лайков: {'есть' if st['liked_cache'] else 'НЕТ'}"
        + (f" ({st['liked_cache_path']})" if st['liked_cache_path'] else ""),
        f"История: {'есть' if st['history'] else 'НЕТ'}",
        f"Обложки: {st['covers_count']} шт. в {COVERS_DIR}",
    ]
    QMessageBox.information(parent, "Dynamic Island — статус", "\n".join(lines))