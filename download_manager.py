"""
Фоновая предзагрузка пачки треков через ThreadPoolExecutor.
"""

import os
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QObject, pyqtSignal, QTimer

import config


class _DownloadSignals(QObject):
    ready = pyqtSignal(str, object)  # tid, path | None


class DownloadManager:
    def __init__(self, media_service):
        self._svc = media_service
        self._executor = ThreadPoolExecutor(max_workers=config.DOWNLOAD_WORKERS)
        self._paths: dict[str, str] = {}
        self._futures: dict[str, object] = {}
        self._callbacks: dict[str, list] = {}
        self._waiters: set[str] = set()
        self._lock = threading.Lock()

        self._signals = _DownloadSignals()
        self._signals.ready.connect(self._fire_callbacks)

    # ------------------------------------------------------------------ #
    def prefetch(self, tracks: list[dict]) -> None:
        for t in tracks:
            self.prefetch_one(t)

    def prefetch_one(self, track: dict) -> None:
        tid = track["id"]
        with self._lock:
            if tid in self._paths or tid in self._futures:
                return
            fut = self._executor.submit(self._download, track)
            self._futures[tid] = fut

    # ------------------------------------------------------------------ #
    def get_path(self, track: dict) -> str | None:
        tid = track["id"]
        with self._lock:
            if tid in self._paths:
                return self._paths[tid]
            fut = self._futures.get(tid)
        if fut is None:
            return self._download(track)
        try:
            return fut.result(timeout=config.DOWNLOAD_TIMEOUT)
        except Exception as e:
            print(f"[download] ошибка ожидания {tid}: {e}")
            return None

    def get_path_async(self, track: dict, callback) -> None:
        tid = track["id"]
        need_waiter = False
        fut = None
        with self._lock:
            if tid in self._paths:
                path = self._paths[tid]
                QTimer.singleShot(0, lambda: callback(path))
                return
            fut = self._futures.get(tid)
            if fut is None:
                fut = self._executor.submit(self._download, track)
                self._futures[tid] = fut
            self._callbacks.setdefault(tid, []).append(callback)
            need_waiter = tid not in self._waiters
            if need_waiter:
                self._waiters.add(tid)

        if need_waiter:
            def waiter():
                try:
                    path = fut.result(timeout=config.DOWNLOAD_TIMEOUT)
                except Exception as e:
                    print(f"[download] async ошибка {tid}: {e}")
                    path = None
                # сигнал — доставится в GUI-поток
                self._signals.ready.emit(tid, path)
            threading.Thread(target=waiter, daemon=True).start()

    def _fire_callbacks(self, tid: str, path) -> None:
        with self._lock:
            cbs = self._callbacks.pop(tid, [])
            self._waiters.discard(tid)
            self._futures.pop(tid, None)
        for cb in cbs:
            try:
                cb(path)
            except Exception as e:
                print(f"[download] callback error: {e}")

    def is_ready(self, track: dict) -> bool:
        with self._lock:
            return track["id"] in self._paths

    # ------------------------------------------------------------------ #
    def cleanup_old(self, current_index: int, playlist: list[dict]) -> None:
        if current_index < 0 or not playlist:
            return
        keep_from = max(0, current_index - config.DOWNLOAD_KEEP_PREV)
        keep_ids = {t["id"] for t in playlist[keep_from:]}
        to_remove = []
        with self._lock:
            for tid, path in list(self._paths.items()):
                if tid not in keep_ids:
                    to_remove.append((tid, path))
            for tid, path in to_remove:
                self._paths.pop(tid, None)
        for tid, path in to_remove:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception as e:
                print(f"[download] не удалось удалить {path}: {e}")

    def cleanup_all(self) -> None:
        with self._lock:
            paths = list(self._paths.values())
            self._paths.clear()
            self._futures.clear()
            self._callbacks.clear()
            self._waiters.clear()
        for p in paths:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    def _download(self, track: dict) -> str | None:
        url = self._svc.get_stream_url(track)
        if not url:
            time.sleep(0.5)
            url = self._svc.get_stream_url(track)
        if not url:
            print(f"[download] не удалось получить URL для {track['id']}")
            return None

        try:
            import requests
            r = requests.get(url, stream=True, timeout=config.DOWNLOAD_TIMEOUT)
            r.raise_for_status()
            tmp = tempfile.NamedTemporaryFile(
                delete=False, suffix=".mp3",
                prefix="island_", dir=tempfile.gettempdir(),
            )
            size = 0
            for chunk in r.iter_content(chunk_size=config.DOWNLOAD_CHUNK_SIZE):
                if chunk:
                    tmp.write(chunk)
                    size += len(chunk)
            tmp.close()
            if size == 0:
                print(f"[download] пустой файл для {track['id']}")
                try:
                    os.remove(tmp.name)
                except Exception:
                    pass
                return None
            with self._lock:
                self._paths[track["id"]] = tmp.name
            return tmp.name
        except Exception as e:
            print(f"[download] ошибка {track['id']}: {e}")
            return None