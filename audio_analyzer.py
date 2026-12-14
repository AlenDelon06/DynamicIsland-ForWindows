"""
Захват системного звука (loopback) + FFT + выделение баса.
Отдаёт уровень баса 0..1.

Импорт soundcard — ЛЕНИВЫЙ (внутри _check_audio()), чтобы не трогать COM
до инициализации Qt/OLE. Иначе на Windows: OleInitialize() failed 0x80010106.
"""

import threading
import time

import config


# --- ленивые зависимости ---
_AUDIO_OK = None
np = None
sc = None


def _check_audio() -> bool:
    global _AUDIO_OK, np, sc
    if _AUDIO_OK is not None:
        return _AUDIO_OK
    try:
        import numpy as _np
        import soundcard as _sc
        np = _np
        sc = _sc
        _AUDIO_OK = True
    except ImportError as e:
        print(f"[audio] import error: {e}")
        _AUDIO_OK = False
    return _AUDIO_OK


class AudioAnalyzer:
    def __init__(self, samplerate: int = 44100, block_ms: int = 50):
        self._samplerate = samplerate
        self._block_frames = int(samplerate * block_ms / 1000)
        self._block_ms = block_ms

        self._bass_level = 0.0
        self._lock = threading.Lock()
        self._running = False
        self._thread = None
        self._mic = None

        # границы басовой полосы (Гц)
        self._bass_lo = 20.0
        self._bass_hi = 250.0

        # сглаживание
        self._smooth = 0.0

        # порог шума (rms ниже — считаем тишиной)
        self._noise_floor = 40.0

    @property
    def available(self) -> bool:
        return _check_audio()

    def start(self) -> None:
        if not _check_audio() or self._running:
            return

        # --- диагностика: все устройства вывода ---
        try:
            speakers = sc.all_speakers()
            print("[audio] available speakers:")
            for i, s in enumerate(speakers):
                print(f"  {i}: {s.name}")
            print(f"[audio] default: {sc.default_speaker().name}")
        except Exception as e:
            print(f"[audio] enumerate error: {e}")

        # --- выбор устройства ---
        # Пытаемся найти наушники/колонки по имени, иначе — default.
        try:
            speakers = sc.all_speakers()
            chosen = None
            for s in speakers:
                name = (s.name or "").lower()
                if "headphone" in name or "наушник" in name:
                    chosen = s
                    break
            if chosen is None:
                for s in speakers:
                    name = (s.name or "").lower()
                    if "speaker" in name or "колонк" in name or "dynamics" in name:
                        chosen = s
                        break
            if chosen is None:
                chosen = sc.default_speaker()

            print(f"[audio] using speaker: {chosen.name}")
            self._mic = sc.get_microphone(
                id=str(chosen.name), include_loopback=True
            )
        except Exception as e:
            print(f"[audio] loopback недоступен: {e}")
            self._mic = None
            return

        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        print("[audio] analyzer запущен")

    def stop(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=0.5)
            self._thread = None
        self._mic = None
        with self._lock:
            self._bass_level = 0.0
            self._smooth = 0.0
        print("[audio] analyzer остановлен")

    def get_bass(self) -> float:
        with self._lock:
            return self._bass_level

    def _loop(self) -> None:
        if self._mic is None:
            return
        try:
            with self._mic.recorder(samplerate=self._samplerate,
                                    channels=1,
                                    blocksize=self._block_frames) as rec:
                while self._running:
                    try:
                        data = rec.record(numframes=self._block_frames)
                    except Exception:
                        time.sleep(0.05)
                        continue
                    if data is None or len(data) == 0:
                        continue
                    mono = data[:, 0] if data.ndim > 1 else data
                    level = self._fft_bass(mono)
                    with self._lock:
                        # асимметричное сглаживание: быстро вверх, медленно вниз
                        if level > self._smooth:
                            self._smooth = self._smooth * 0.5 + level * 0.5
                        else:
                            self._smooth = self._smooth * 0.9 + level * 0.1
                        self._bass_level = max(0.0, min(1.0, self._smooth))
        except Exception as e:
            print(f"[audio] ошибка записи: {e}")
            self._running = False

    def _fft_bass(self, samples) -> float:
        n = len(samples)
        if n == 0:
            return 0.0

        window = np.hanning(n)
        spectrum = np.abs(np.fft.rfft(samples * window))
        freqs = np.fft.rfftfreq(n, d=1.0 / self._samplerate)

        mask = (freqs >= self._bass_lo) & (freqs <= self._bass_hi)
        if not np.any(mask):
            return 0.0

        band = spectrum[mask]
        rms = float(np.sqrt(np.mean(band * band))) if band.size else 0.0

        # --- ДИАГНОСТИКА: раскомментируй, чтобы видеть rms ---
        #print(f"[audio] rms={rms:.1f}")

        # --- порог шума ---
        if rms < self._noise_floor:
            return 0.0

        level = min(1.0, rms / 250.0)
        return level