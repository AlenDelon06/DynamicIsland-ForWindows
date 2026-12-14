"""
Погода для Рязани через Open-Meteo (без API-ключа).
Асинхронный запрос в фоне, результат — в GUI-поток через сигнал.
"""

import time
import threading
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QObject, pyqtSignal

import config


class _WeatherSignals(QObject):
    ready = pyqtSignal(object)


class WeatherService:
    def __init__(self):
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._signals = _WeatherSignals()
        self._lock = threading.Lock()
        self._cache: dict | None = None
        self._cache_ts: float = 0.0

    # ------------------------------------------------------------------ #
    def fetch_async(self, callback) -> None:
        def worker():
            data = self._fetch_sync()
            self._signals.ready.emit(data)

        def _on_ready(data):
            try:
                self._signals.ready.disconnect(_on_ready)
            except Exception:
                pass
            callback(data)

        self._signals.ready.connect(_on_ready)
        self._executor.submit(worker)

    # ------------------------------------------------------------------ #
    def _fetch_sync(self) -> dict | None:
        now = time.monotonic()
        with self._lock:
            if (self._cache is not None
                    and (now - self._cache_ts) * 1000 < config.WEATHER_REFRESH_MS):
                return self._cache

        try:
            import requests
            url = (
                "https://api.open-meteo.com/v1/forecast"
                f"?latitude={config.WEATHER_LAT}"
                f"&longitude={config.WEATHER_LON}"
                "&current=temperature_2m,relative_humidity_2m,"
                "apparent_temperature,weather_code,wind_speed_10m,"
                "wind_direction_10m,surface_pressure"
                "&daily=sunrise,sunset"
                "&timezone=auto"
                "&forecast_days=1"
            )
            r = requests.get(url, timeout=config.WEATHER_TIMEOUT)
            r.raise_for_status()
            data = r.json()

            cur = data.get("current") or {}
            daily = data.get("daily") or {}

            if cur.get("temperature_2m") is None:
                print("[weather] нет данных в ответе")
                return None

            sunrise_list = daily.get("sunrise") or []
            sunset_list = daily.get("sunset") or []

            result = {
                "code": int(cur.get("weather_code", 0)),
                "temp": float(cur.get("temperature_2m", 0)),
                "humidity": float(cur.get("relative_humidity_2m", 0)),
                "apparent_temp": float(cur.get("apparent_temperature", 0)),
                "wind_speed": float(cur.get("wind_speed_10m", 0)),
                "wind_dir": float(cur.get("wind_direction_10m", 0)),
                "pressure": float(cur.get("surface_pressure", 0)),
                "sunrise": sunrise_list[0] if sunrise_list else None,
                "sunset": sunset_list[0] if sunset_list else None,
            }
            with self._lock:
                self._cache = result
                self._cache_ts = time.monotonic()
            print(f"[weather] {config.WEATHER_CITY}: {result['temp']}°, "
                  f"hum={result['humidity']}%, wind={result['wind_speed']}")
            return result
        except Exception as e:
            print(f"[weather] ошибка запроса: {e}")
            return None

    # ------------------------------------------------------------------ #
    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)