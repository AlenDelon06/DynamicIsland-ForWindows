"""
Обёртка над yandex_music для медиаплеера острова.
"""

import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

try:
    from yandex_music import Client
    _YM_OK = True
except ImportError:
    _YM_OK = False

if getattr(sys, "frozen", False):
    _ROOT = Path(sys.executable).parent
else:
    _ROOT = Path(__file__).parent

_WIDGETS = _ROOT / "widgets"

TOKEN_FILE = _ROOT / "yandex_token.txt"
HISTORY_FILE = _ROOT / "played_history.json"

_LIKED_CACHE_WIDGETS = _WIDGETS / "liked_tracks.json"
_LIKED_CACHE_ROOT = _ROOT / "liked_tracks.json"
LIKED_CACHE = (
    _LIKED_CACHE_WIDGETS if _LIKED_CACHE_WIDGETS.exists() else _LIKED_CACHE_ROOT
)

COVERS_DIR = (
    _WIDGETS / "covers" if _WIDGETS.exists() else _ROOT / "covers"
)

MAX_HISTORY = 200

DOWNLOAD_INFO_PAUSE = 0.5
DOWNLOAD_INFO_RETRIES = 3
DOWNLOAD_INFO_RETRY_DELAY = 1.0


class _WaveSignals(QObject):
    start_ready = pyqtSignal(list)
    next_ready = pyqtSignal(list)
    liked_ready = pyqtSignal(list)
    like_done = pyqtSignal(bool)
    search_ready = pyqtSignal(str, list)


class MediaService:
    def __init__(self):
        self._client = None
        self._wave_session = None
        self._played_ids: set[str] = set()
        self._history_dirty = False

        self._lock = threading.RLock()
        self._download_lock = threading.Lock()
        self._last_download_ts = 0.0

        self._executor = ThreadPoolExecutor(max_workers=1)
        self._signals = _WaveSignals()

        self._liked_tracks: list[dict] = []
        self._liked_cache_ts: float = 0.0
        self._liked_pending = False

        self._lyrics_cache: dict[str, str | None] = {}

        TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
        COVERS_DIR.mkdir(parents=True, exist_ok=True)

        self._load_history()
        self._load_liked_cache()

    # ------------------------------------------------------------------ #
    #  История прослушиваний                                             #
    # ------------------------------------------------------------------ #
    def _load_history(self) -> None:
        if not HISTORY_FILE.exists():
            return
        try:
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                self._played_ids = set(str(x) for x in data[-MAX_HISTORY:])
                print(f"[history] загружено {len(self._played_ids)} ID")
        except Exception as e:
            print(f"[history] ошибка загрузки: {e}")

    def _save_history(self) -> None:
        if not self._history_dirty:
            return
        try:
            HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
            ids = list(self._played_ids)[-MAX_HISTORY:]
            HISTORY_FILE.write_text(
                json.dumps(ids, ensure_ascii=False),
                encoding="utf-8",
            )
            self._history_dirty = False
        except Exception as e:
            print(f"[history] ошибка сохранения: {e}")

    def reset_history(self) -> None:
        with self._lock:
            count = len(self._played_ids)
            self._played_ids = set()
            self._history_dirty = False
            try:
                if HISTORY_FILE.exists():
                    HISTORY_FILE.unlink()
            except Exception as e:
                print(f"[history] не удалось удалить файл: {e}")
        print(f"[history] сброшено {count} ID, файл удалён")

    # ------------------------------------------------------------------ #
    #  Кэш «Мне нравится»                                                #
    # ------------------------------------------------------------------ #
    def _fix_cover_path(self, track: dict) -> None:
        tid = track.get("id")
        if not tid:
            return
        cur = track.get("cover_path")
        if cur and os.path.exists(cur):
            return
        local = self._cover_path_for(str(tid))
        if local:
            track["cover_path"] = local
        else:
            track.pop("cover_path", None)

    def _load_liked_cache(self) -> None:
        if not LIKED_CACHE.exists():
            return
        try:
            data = json.loads(LIKED_CACHE.read_text(encoding="utf-8"))
            tracks = data.get("tracks", [])
            for t in tracks:
                self._fix_cover_path(t)
            self._liked_tracks = tracks
            self._liked_cache_ts = float(data.get("ts", 0.0))
            print(f"[liked] кэш загружен: {len(self._liked_tracks)} треков")
        except Exception as e:
            print(f"[liked] ошибка загрузки кэша: {e}")

    def _save_liked_cache(self) -> None:
        try:
            LIKED_CACHE.parent.mkdir(parents=True, exist_ok=True)
            safe_tracks = []
            for t in self._liked_tracks:
                cover_path = t.get("cover_path")
                if cover_path and not os.path.exists(cover_path):
                    cover_path = None
                safe = {
                    "id": t.get("id"),
                    "title": t.get("title"),
                    "artist": t.get("artist"),
                    "duration_ms": t.get("duration_ms"),
                    "cover_url": t.get("cover_url"),
                    "cover_path": cover_path,
                }
                safe_tracks.append(safe)
            data = {
                "ts": self._liked_cache_ts,
                "tracks": safe_tracks,
            }
            LIKED_CACHE.write_text(
                json.dumps(data, ensure_ascii=False),
                encoding="utf-8",
            )
            print(f"[liked] кэш сохранён: {len(safe_tracks)} треков")
        except Exception as e:
            print(f"[liked] ошибка сохранения кэша: {e}")

    def get_liked_tracks_async(self, callback,
                               force_refresh: bool = False) -> None:
        """
        Если кэш есть и force_refresh=False — отдаём из кэша сразу.
        В сеть идём только при force_refresh=True.
        """
        if not force_refresh and self._liked_tracks:
            print("[liked] отдаём из кэша")
            callback(self._liked_tracks)
            return

        if self._liked_pending:
            def _on_ready_pending(tracks):
                try:
                    self._signals.liked_ready.disconnect(_on_ready_pending)
                except Exception:
                    pass
                callback(tracks)
            self._signals.liked_ready.connect(_on_ready_pending)
            return

        self._liked_pending = True

        def worker():
            try:
                tracks = self._get_liked_tracks_sync()
                if tracks:
                    self._liked_tracks = tracks
                    self._liked_cache_ts = time.time()
                    self._save_liked_cache()
                else:
                    tracks = self._liked_tracks
            except Exception as e:
                print(f"[liked] ошибка загрузки: {e}")
                tracks = self._liked_tracks
            self._liked_pending = False
            self._signals.liked_ready.emit(tracks)

        def _on_ready(tracks):
            try:
                self._signals.liked_ready.disconnect(_on_ready)
            except Exception:
                pass
            callback(tracks)

        self._signals.liked_ready.connect(_on_ready)
        self._executor.submit(worker)

    def _get_liked_tracks_sync(self) -> list[dict]:
        import config
        client = self._ensure_client()
        result = client.users_likes_tracks()
        if not result or not result.tracks:
            return []

        track_ids = []
        for short in result.tracks:
            tid = getattr(short, "track_id", None)
            if tid:
                track_ids.append(str(tid))

        if not track_ids:
            return []

        print(f"[liked] всего треков: {len(track_ids)}, грузим пакетами...")

        out = []
        batch_size = config.LIKED_BATCH_SIZE
        for i in range(0, len(track_ids), batch_size):
            batch_ids = track_ids[i:i + batch_size]
            try:
                tracks = client.tracks(batch_ids)
                if tracks:
                    for track in tracks:
                        if track is not None:
                            d = self._track_to_dict(track)
                            local = self._cover_path_for(d["id"])
                            if local:
                                d["cover_path"] = local
                            out.append(d)
                print(f"[liked] загружено {len(out)}/{len(track_ids)}")
            except Exception as e:
                print(f"[liked] ошибка пакета {i}-{i+len(batch_ids)}: {e}")
                time.sleep(2.0)

            if i + batch_size < len(track_ids):
                time.sleep(config.LIKED_BATCH_PAUSE)

        print(f"[liked] итого загружено {len(out)} треков")
        self._prefetch_liked_covers(out)
        return out

    def _cover_path_for(self, track_id: str) -> str | None:
        p = COVERS_DIR / f"{track_id}.png"
        if p.exists() and p.stat().st_size > 0:
            return str(p)
        return None

    def _prefetch_liked_covers(self, tracks: list[dict]) -> None:
        import config

        def worker():
            for t in tracks:
                url = t.get("cover_url")
                tid = t.get("id")
                if not url or not tid:
                    continue
                if self._cover_path_for(tid):
                    continue
                try:
                    import requests
                    r = requests.get(url, timeout=config.LIKED_COVER_TIMEOUT)
                    r.raise_for_status()
                    p = COVERS_DIR / f"{tid}.png"
                    p.write_bytes(r.content)
                except Exception as e:
                    print(f"[liked] ошибка обложки {tid}: {e}")
                    continue

        self._executor.submit(worker)

    # ------------------------------------------------------------------ #
    def _ensure_client(self):
        if self._client is not None:
            return self._client
        if not _YM_OK:
            raise RuntimeError("yandex_music не установлен")
        if not TOKEN_FILE.exists():
            raise FileNotFoundError(f"Нет файла токена: {TOKEN_FILE}")
        token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if not token:
            raise ValueError("Файл токена пустой")
        self._client = Client(token).init()
        return self._client

    def has_history(self) -> bool:
        return bool(self._played_ids)

    # ------------------------------------------------------------------ #
    #  Поиск                                                             #
    # ------------------------------------------------------------------ #
    def search_async(self, query: str, callback, limit: int = 10) -> None:
        query = (query or "").strip()
        if not query:
            callback([])
            return

        def worker():
            try:
                results = self._search_sync(query, limit)
            except Exception as e:
                print(f"[media_service] search_async error: {e}")
                results = []
            self._signals.search_ready.emit(query, results)

        def _on_ready(q, results):
            try:
                self._signals.search_ready.disconnect(_on_ready)
            except Exception:
                pass
            if q == query:
                callback(results)

        self._signals.search_ready.connect(_on_ready)
        self._executor.submit(worker)

    def _search_sync(self, query: str, limit: int) -> list[dict]:
        try:
            client = self._ensure_client()
        except Exception as e:
            print(f"[media_service] клиент недоступен: {e}")
            return []
        try:
            result = client.search(query, type_="track")
        except Exception as e:
            print(f"[media_service] ошибка поиска: {e}")
            return []
        if not result or not result.tracks or not result.tracks.results:
            return []
        return [self._track_to_dict(t)
                for t in result.tracks.results[:limit]]

    def search(self, query: str, limit: int = 10) -> list[dict]:
        return self._search_sync(query, limit)

    def like_track_async(self, track_id: str, callback=None) -> None:
        def worker():
            try:
                ok = bool(
                    self._ensure_client().users_likes_tracks_add(track_id)
                )
            except Exception as e:
                print(f"[liked] ошибка лайка: {e}")
                ok = False
            self._signals.like_done.emit(ok)

        def _on_done(ok):
            try:
                self._signals.like_done.disconnect(_on_done)
            except Exception:
                pass
            if callback:
                callback(ok)

        self._signals.like_done.connect(_on_done)
        self._executor.submit(worker)

    # ------------------------------------------------------------------ #
    #  Текст песни                                                       #
    # ------------------------------------------------------------------ #
    def get_lyrics_async(self, track: dict, callback) -> None:
        """callback(lyrics: str | None)."""
        tid = track.get("id")
        if not tid:
            callback(None)
            return

        if tid in self._lyrics_cache:
            callback(self._lyrics_cache[tid])
            return

        def worker():
            try:
                client = self._ensure_client()
                tracks = client.tracks([str(tid)])
                if not tracks:
                    self._signals.search_ready.emit(f"__lyrics__{tid}", [])
                    return
                t = tracks[0]
                lyrics_obj = t.get_lyrics() if hasattr(t, "get_lyrics") else None
                text = None
                if lyrics_obj is not None:
                    fetch = getattr(lyrics_obj, "fetch_lyrics", None)
                    if callable(fetch):
                        text = fetch()
                    else:
                        text = str(lyrics_obj) if lyrics_obj else None
                self._lyrics_cache[tid] = text
            except Exception as e:
                print(f"[lyrics] ошибка {tid}: {e}")
                self._lyrics_cache[tid] = None
            self._signals.search_ready.emit(
                f"__lyrics__{tid}", [self._lyrics_cache.get(tid)]
            )

        def _on_ready(q, results):
            if q != f"__lyrics__{tid}":
                return
            try:
                self._signals.search_ready.disconnect(_on_ready)
            except Exception:
                pass
            callback(results[0] if results else None)

        self._signals.search_ready.connect(_on_ready)
        self._executor.submit(worker)

    # ------------------------------------------------------------------ #
    #  Волна                                                             #
    # ------------------------------------------------------------------ #
    def wave_start_async(self, batch_size: int, reset_history: bool,
                         callback) -> None:
        def worker():
            try:
                batch = self._wave_start_sync(batch_size, reset_history)
            except Exception as e:
                print(f"[wave] async start error: {e}")
                batch = []
            self._signals.start_ready.emit(batch)

        def _on_ready(batch):
            try:
                self._signals.start_ready.disconnect(_on_ready)
            except Exception:
                pass
            callback(batch)

        self._signals.start_ready.connect(_on_ready)
        self._executor.submit(worker)

    def wave_next_batch_async(self, batch_size: int, callback) -> None:
        def worker():
            try:
                batch = self._wave_next_batch_sync(batch_size)
            except Exception as e:
                print(f"[wave] async next error: {e}")
                batch = []
            self._signals.next_ready.emit(batch)

        def _on_ready(batch):
            try:
                self._signals.next_ready.disconnect(_on_ready)
            except Exception:
                pass
            callback(batch)

        self._signals.next_ready.connect(_on_ready)
        self._executor.submit(worker)

    def _wave_start_sync(self, batch_size: int = 15,
                         reset_history: bool = True) -> list[dict]:
        import config
        try:
            client = self._ensure_client()

            with self._lock:
                if reset_history:
                    self._played_ids = set()
                    self._history_dirty = True
                    self._save_history()
                    try:
                        reset_ok = client.rotor_wave_last_reset()
                        print(f"[wave] rotor_wave_last_reset -> {reset_ok}")
                    except Exception as e:
                        print(f"[wave] rotor_wave_last_reset error: {e}")

                queue = list(self._played_ids) if self._played_ids else None
                print(f"[wave] queue size при создании сессии: "
                      f"{len(queue) if queue else 0}")

                self._wave_session = client.rotor_session_new(
                    [config.WAVE_SEED],
                    queue=queue,
                )
                print("[wave] radio_session_id:",
                      getattr(self._wave_session, "radio_session_id", None))
                print("[wave] accepted_seeds:",
                      getattr(self._wave_session, "accepted_seeds", None))

                return self._wave_fetch_tracks(batch_size)
        except Exception as e:
            print(f"[media_service] ошибка wave_start: {e}")
            with self._lock:
                self._wave_session = None
            return []

    def _wave_next_batch_sync(self, batch_size: int = 15) -> list[dict]:
        if self._wave_session is None:
            return self._wave_start_sync(batch_size, reset_history=True)

        for attempt in range(3):
            try:
                with self._lock:
                    sid = self._session_id()
                    if not sid:
                        need_restart = True
                    else:
                        queue = (list(self._played_ids)
                                 if self._played_ids else None)
                        new_session = self._client.rotor_session_tracks(
                            sid, queue=queue
                        )
                        if new_session is not None:
                            self._wave_session = new_session
                        batch = self._wave_fetch_tracks(batch_size)
                        need_restart = False

                if need_restart:
                    return self._wave_start_sync(batch_size,
                                                 reset_history=False)

                if batch:
                    return batch
                print(f"[wave] попытка {attempt + 1}: пусто после фильтра")
            except Exception as e:
                print(f"[media_service] ошибка wave_next_batch: {e}")

        print("[wave] 3 попытки пусты — стартуем новую волну (без сброса истории)")
        return self._wave_start_sync(batch_size, reset_history=False)

    # ------------------------------------------------------------------ #
    #  Фидбек                                                            #
    # ------------------------------------------------------------------ #
    def wave_feedback_started(self, track: dict) -> None:
        import config
        if not config.WAVE_FEEDBACK_ENABLED:
            return
        self._executor.submit(self._feedback_started_sync, track)

    def wave_feedback_finished(self, track: dict, played_seconds: float) -> None:
        import config
        if not config.WAVE_FEEDBACK_ENABLED:
            return
        self._executor.submit(self._feedback_finished_sync, track,
                              played_seconds)

    def wave_feedback_skip(self, track: dict, played_seconds: float) -> None:
        import config
        if not config.WAVE_FEEDBACK_ENABLED:
            return
        self._executor.submit(self._feedback_skip_sync, track, played_seconds)

    def _feedback_started_sync(self, track: dict) -> None:
        with self._lock:
            if self._wave_session is None:
                return
            sid = self._session_id()
            if not sid:
                return
            try:
                self._client.rotor_session_feedback_radio_started(
                    sid, track["id"], 0
                )
            except Exception as e:
                print(f"[media_service] feedback_started: {e}")

    def _feedback_finished_sync(self, track: dict,
                                played_seconds: float) -> None:
        with self._lock:
            if self._wave_session is None:
                return
            sid = self._session_id()
            if not sid:
                return
            try:
                self._client.rotor_session_feedback_track_finished(
                    sid, track["id"], int(played_seconds)
                )
            except Exception as e:
                print(f"[media_service] feedback_finished: {e}")

    def _feedback_skip_sync(self, track: dict,
                            played_seconds: float) -> None:
        with self._lock:
            if self._wave_session is None:
                return
            sid = self._session_id()
            if not sid:
                return
            try:
                self._client.rotor_session_feedback_skip(
                    sid, track["id"], int(played_seconds)
                )
            except Exception as e:
                print(f"[media_service] feedback_skip: {e}")

    # ------------------------------------------------------------------ #
    def _session_id(self):
        if self._wave_session is None:
            return None
        return getattr(self._wave_session, "radio_session_id", None)

    def _wave_fetch_tracks(self, batch_size: int) -> list[dict]:
        batch = None
        if hasattr(self._wave_session, "sequence"):
            batch = self._wave_session.sequence
        elif hasattr(self._wave_session, "tracks"):
            batch = self._wave_session.tracks
        elif hasattr(self._wave_session, "get_tracks"):
            batch = self._wave_session.get_tracks()

        if not batch:
            print("[wave] нет треков в сессии (sequence пустой)")
            self._save_history()
            return []

        total = len(batch)
        skipped = 0
        out = []
        for item in batch[:batch_size * 3]:
            track = getattr(item, "track", item)
            if track is None:
                continue
            tid = str(track.id)
            if tid in self._played_ids:
                skipped += 1
                continue
            self._played_ids.add(tid)
            self._history_dirty = True
            out.append(self._track_to_dict(track))
            if len(out) >= batch_size:
                break

        self._save_history()
        print(f"[wave] fetch: в сессии {total}, пропущено {skipped}, "
              f"взято {len(out)}, всего played_ids {len(self._played_ids)}")
        return out

    # ------------------------------------------------------------------ #
    #  Стрим-URL (с ленивой подгрузкой _track)                           #
    # ------------------------------------------------------------------ #
    def get_stream_url(self, track_dict: dict) -> str | None:
        track = track_dict.get("_track")
        if track is None:
            tid = track_dict.get("id")
            if not tid:
                return None
            try:
                client = self._ensure_client()
                tracks = client.tracks([str(tid)])
                if tracks:
                    track = tracks[0]
                    track_dict["_track"] = track
            except Exception as e:
                print(f"[media_service] ошибка догрузки трека {tid}: {e}")
                return None
            if track is None:
                return None

        with self._download_lock:
            now = time.monotonic()
            since = now - self._last_download_ts
            if since < DOWNLOAD_INFO_PAUSE:
                time.sleep(DOWNLOAD_INFO_PAUSE - since)

            for attempt in range(DOWNLOAD_INFO_RETRIES):
                try:
                    infos = track.get_download_info(get_direct_links=True)
                except Exception as e:
                    msg = str(e)
                    is_429 = "429" in msg or "Concurrency" in msg
                    print(f"[media_service] ошибка get_download_info "
                          f"(попытка {attempt + 1}): {e}")
                    self._last_download_ts = time.monotonic()
                    if is_429 and attempt < DOWNLOAD_INFO_RETRIES - 1:
                        time.sleep(DOWNLOAD_INFO_RETRY_DELAY * (attempt + 1))
                        continue
                    return None

                self._last_download_ts = time.monotonic()
                if not infos:
                    return None
                info = infos[-1]
                return getattr(info, "direct_link", None)

        return None

    def get_cover_url(self, track_dict: dict) -> str | None:
        return track_dict.get("cover_url")

    # ------------------------------------------------------------------ #
    def shutdown(self) -> None:
        self._save_history()
        self._executor.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------------ #
    @staticmethod
    def _track_to_dict(track) -> dict:
        artists = ", ".join(a.name for a in track.artists)
        return {
            "id": str(track.id),
            "title": track.title or "Без названия",
            "artist": artists or "Неизвестен",
            "duration_ms": int(track.duration_ms or 0),
            "cover_url": MediaService._cover_url(track),
            "_track": track,
        }

    @staticmethod
    def _cover_url(track) -> str | None:
        if not track.cover_uri:
            return None
        return "https://" + track.cover_uri.replace("%%", "400x400")