"""
Анализ mp3 → bass_curve (массив 0..1 по окнам 50 мс).
Декодер: pydub + ffmpeg (ffmpeg.exe рядом с проектом / exe, иначе — PATH).

Экспорт:
    BassAnalyzer()
        .analyze_file(path, track_id, save_to_disk=False) -> bool
        .has_curve(track_id) -> bool
        .get_bass_at(track_id, position_ms) -> float
        .load_from_disk(track_id) -> bool
        .load_all() -> None
        .clear_memory(track_id=None) -> None
"""

import json
import os
import sys
import threading
from pathlib import Path

import config


if getattr(sys, "frozen", False):
    _ROOT = Path(sys.executable).parent
else:
    _ROOT = Path(__file__).parent


def _storage_root() -> Path:
    if config.MUSIC_STORAGE_DIR:
        return Path(config.MUSIC_STORAGE_DIR)
    return _ROOT


def _ffmpeg_path() -> str | None:
    """Ищет ffmpeg.exe рядом с проектом / exe. Если нет — None (pydub возьмёт из PATH)."""
    candidates = []
    if getattr(sys, "frozen", False):
        candidates.append(_ROOT / "ffmpeg.exe")
    candidates.append(Path(__file__).parent / "ffmpeg.exe")
    for p in candidates:
        if p.exists():
            return str(p)
    return None


def _ffprobe_path(ffmpeg: str | None) -> str | None:
    if not ffmpeg:
        return None
    p = Path(ffmpeg).with_name("ffprobe.exe")
    return str(p) if p.exists() else None


BASS_CACHE_DIR = _storage_root() / config.BASS_CACHE_DIR
BASS_CACHE_JSON = _storage_root() / config.BASS_CACHE_JSON


class BassAnalyzer:
    def __init__(self):
        self._curves: dict[str, list[float]] = {}
        self._lock = threading.RLock()
        self._disk_index: set[str] = set()

        BASS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self._load_index()

    # ------------------------------------------------------------------ #
    def _load_index(self) -> None:
        """Загрузить список track_id, для которых есть bass_cache/*.json."""
        if not BASS_CACHE_JSON.exists():
            return
        try:
            data = json.loads(BASS_CACHE_JSON.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                self._disk_index = set(data.keys())
            elif isinstance(data, list):
                self._disk_index = set(str(x) for x in data)
            print(f"[bass] disk index: {len(self._disk_index)} треков")
        except Exception as e:
            print(f"[bass] ошибка загрузки индекса: {e}")

    def _save_index(self) -> None:
        try:
            BASS_CACHE_JSON.parent.mkdir(parents=True, exist_ok=True)
            BASS_CACHE_JSON.write_text(
                json.dumps({tid: True for tid in self._disk_index},
                           ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            print(f"[bass] ошибка сохранения индекса: {e}")

    # ------------------------------------------------------------------ #
    def has_curve(self, track_id: str) -> bool:
        tid = str(track_id)
        with self._lock:
            if tid in self._curves:
                return True
            if tid in self._disk_index:
                return self.load_from_disk(tid)
        return False

    def get_bass_at(self, track_id: str, position_ms: float) -> float:
        tid = str(track_id)
        with self._lock:
            curve = self._curves.get(tid)
            if curve is None:
                if tid in self._disk_index:
                    if not self.load_from_disk(tid):
                        return 0.0
                    curve = self._curves.get(tid)
                if curve is None:
                    return 0.0
        if not curve:
            return 0.0
        idx = int(position_ms / config.BASS_ANALYZE_WINDOW_MS)
        if idx < 0:
            idx = 0
        if idx >= len(curve):
            idx = len(curve) - 1
        return curve[idx]

    # ------------------------------------------------------------------ #
    def load_from_disk(self, track_id: str) -> bool:
        tid = str(track_id)
        path = BASS_CACHE_DIR / f"{tid}.json"
        if not path.exists():
            return False
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            curve = data.get("curve") if isinstance(data, dict) else data
            if not isinstance(curve, list):
                return False
            curve = [float(x) for x in curve]
            with self._lock:
                self._curves[tid] = curve
                self._disk_index.add(tid)
            return True
        except Exception as e:
            print(f"[bass] ошибка загрузки {tid}: {e}")
            return False

    def load_all(self) -> None:
        if not BASS_CACHE_DIR.exists():
            return
        for p in BASS_CACHE_DIR.glob("*.json"):
            self.load_from_disk(p.stem)

    # ------------------------------------------------------------------ #
    def _save_to_disk(self, track_id: str, curve: list[float]) -> None:
        tid = str(track_id)
        try:
            BASS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            path = BASS_CACHE_DIR / f"{tid}.json"
            path.write_text(
                json.dumps({"curve": curve}, ensure_ascii=False),
                encoding="utf-8",
            )
            with self._lock:
                self._disk_index.add(tid)
            self._save_index()
            print(f"[bass] сохранено на диск: {tid} ({len(curve)} окон)")
        except Exception as e:
            print(f"[bass] ошибка сохранения {tid}: {e}")

    # ------------------------------------------------------------------ #
    def analyze_file(self, path: str, track_id: str,
                     save_to_disk: bool = False) -> bool:
        """
        Декодировать mp3 и посчитать bass_curve.
        save_to_disk=True — сохранить в bass_cache/{id}.json (для saved_music).
        Возвращает True, если анализ успешен.
        """
        tid = str(track_id)
        if not path or not os.path.exists(path):
            print(f"[bass] нет файла: {path}")
            return False
        if self.has_curve(tid):
            return True

        try:
            from pydub import AudioSegment
            import numpy as np
        except ImportError as e:
            print(f"[bass] pydub/numpy не установлены: {e}")
            return False

        ff = _ffmpeg_path()
        if ff:
            AudioSegment.converter = ff
            AudioSegment.ffmpeg = ff
            probe = _ffprobe_path(ff)
            if probe:
                AudioSegment.ffprobe = probe
            print(f"[bass] using ffmpeg: {ff}")
        else:
            print("[bass] ffmpeg не найден рядом — пробую из PATH")

        try:
            audio = AudioSegment.from_file(path)
            audio = audio.set_frame_rate(config.BASS_ANALYZE_SR)
            audio = audio.set_channels(1)
            samples = np.array(audio.get_array_of_samples(), dtype=np.float32)
            if samples.size == 0:
                return False
            samples /= max(1.0, float(np.max(np.abs(samples))))

            sr = config.BASS_ANALYZE_SR
            win = int(sr * config.BASS_ANALYZE_WINDOW_MS / 1000)
            if win < 16:
                win = 16
            n_windows = len(samples) // win
            if n_windows == 0:
                return False

            freqs = np.fft.rfftfreq(win, d=1.0 / sr)
            mask = (freqs >= config.BASS_ANALYZE_LO_HZ) & \
                   (freqs <= config.BASS_ANALYZE_HI_HZ)
            if not np.any(mask):
                return False

            window_fn = np.hanning(win)
            curve: list[float] = []
            floor = config.BASS_ANALYZE_NOISE_FLOOR
            norm = config.BASS_ANALYZE_NORM

            for i in range(n_windows):
                chunk = samples[i * win:(i + 1) * win] * window_fn
                spec = np.abs(np.fft.rfft(chunk))
                band = spec[mask]
                rms = float(np.sqrt(np.mean(band * band))) if band.size else 0.0
                if rms < floor:
                    curve.append(0.0)
                else:
                    curve.append(min(1.0, rms / norm))

            with self._lock:
                self._curves[tid] = curve

            if save_to_disk:
                self._save_to_disk(tid, curve)

            print(f"[bass] анализ {tid}: {len(curve)} окон, "
                  f"max={max(curve):.2f}, avg={sum(curve)/len(curve):.2f}")
            return True
        except Exception as e:
            print(f"[bass] ошибка анализа {tid}: {e}")
            return False

    # ------------------------------------------------------------------ #
    def clear_memory(self, track_id: str | None = None) -> None:
        with self._lock:
            if track_id is None:
                self._curves.clear()
            else:
                self._curves.pop(str(track_id), None)