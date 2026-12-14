"""
Асинхронная загрузка обложек треков с кэшем в памяти.

Загрузка байтов — в фоне (ThreadPoolExecutor), создание QPixmap —
в GUI-потоке (через сигнал). Это требование Qt: QPixmap нельзя
создавать вне GUI-потока.

Использование:
    loader = CoverLoader()
    loader.load(url, callback)   # callback(QPixmap | None)
    loader.shutdown()
"""

import threading
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtGui import QPixmap
from PyQt6.QtCore import QObject, pyqtSignal, Qt

import config


class _Signals(QObject):
    ready = pyqtSignal(str, bytes)      # url, raw bytes
    failed = pyqtSignal(str)            # url


class CoverLoader:
    def __init__(self):
        self._executor = ThreadPoolExecutor(
            max_workers=config.COVER_WORKERS
        )
        self._cache: dict[str, QPixmap] = {}
        self._lock = threading.Lock()
        self._signals = _Signals()
        self._pending: dict[str, list] = {}
        self._signals.ready.connect(self._on_ready)
        self._signals.failed.connect(self._on_failed)

    # ------------------------------------------------------------------ #
    def load(self, url: str, callback) -> None:
        """callback(QPixmap | None) будет вызван в GUI-потоке."""
        if not url:
            callback(None)
            return

        with self._lock:
            if url in self._cache:
                pm = self._cache[url]
                callback(pm)
                return
            if url in self._pending:
                self._pending[url].append(callback)
                return
            self._pending[url] = [callback]

        self._executor.submit(self._download, url)

    # ------------------------------------------------------------------ #
    def _download(self, url: str) -> None:
        try:
            import requests
            r = requests.get(url, timeout=config.COVER_TIMEOUT)
            r.raise_for_status()
            self._signals.ready.emit(url, r.content)
        except Exception as e:
            print(f"[cover] ошибка загрузки {url}: {e}")
            self._signals.failed.emit(url)

    # ------------------------------------------------------------------ #
    def _on_ready(self, url: str, data: bytes) -> None:
        pm = QPixmap()
        if not pm.loadFromData(data):
            print(f"[cover] не удалось декодировать {url}")
            self._on_failed(url)
            return

        side = config.MEDIA_COVER_SIZE * 2
        pm = pm.scaled(
            side, side,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )

        with self._lock:
            self._cache[url] = pm
            callbacks = self._pending.pop(url, [])

        for cb in callbacks:
            try:
                cb(pm)
            except Exception as e:
                print(f"[cover] callback error: {e}")

    def _on_failed(self, url: str) -> None:
        with self._lock:
            callbacks = self._pending.pop(url, [])
        for cb in callbacks:
            try:
                cb(None)
            except Exception as e:
                print(f"[cover] callback error: {e}")

    # ------------------------------------------------------------------ #
    def clear_cache(self) -> None:
        with self._lock:
            self._cache.clear()

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)