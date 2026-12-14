"""
Асинхронный мост PyQt ↔ lotus-lamp с постоянным подключением.

Поток с asyncio-циклом. При старте — подключение к ленте.
При потере соединения — автоматическое переподключение.
Яркость троттлится (раз в 120 мс), чтобы drag не спамил BLE.
Party:
  - если задан AudioAnalyzer — пульсация по реальному басу (0..1);
  - иначе — по псевдо-BPM (синус 120 BPM).
"""

import asyncio
import math
import threading

from PyQt6.QtCore import QObject, pyqtSignal

try:
    from lotus_lamp import LotusLamp
    _LAMP_OK = True
except ImportError:
    _LAMP_OK = False


class LampController(QObject):
    status = pyqtSignal(str)
    party_state_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self._loop = None
        self._thread = None
        self._queue = None
        self._lamp = None
        self._connected = False

        self._party_on = False
        self._party_accent = (255, 255, 255)
        self._party_task = None
        self._analyzer = None

        self._last_brightness = 100
        self._pending_brightness = None
        self._brightness_event = None
        self._brightness_task = None

        self._last_color = (255, 255, 255)

        self._connect_task = None
        self._reconnect_event = None
        self._stop_event = None

        if not _LAMP_OK:
            print("[lamp] lotus-lamp не установлен — управление недоступно")

    # ------------------------------------------------------------------ #
    def start(self) -> None:
        if not _LAMP_OK:
            return
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def shutdown(self) -> None:
        if self._loop is None:
            return
        try:
            fut = asyncio.run_coroutine_threadsafe(self._shutdown(), self._loop)
            fut.result(timeout=3.0)
        except Exception:
            pass
        try:
            self._loop.call_soon_threadsafe(self._loop.stop)
        except Exception:
            pass
        if self._thread is not None:
            self._thread.join(timeout=1.0)

    async def _shutdown(self) -> None:
        if self._stop_event is not None:
            self._stop_event.set()
        if self._reconnect_event is not None:
            self._reconnect_event.set()
        await self._stop_party()
        if self._brightness_task is not None:
            self._brightness_task.cancel()
            try:
                await self._brightness_task
            except (asyncio.CancelledError, Exception):
                pass
        if self._connect_task is not None:
            self._connect_task.cancel()
            try:
                await self._connect_task
            except (asyncio.CancelledError, Exception):
                pass
        await self._disconnect()

    # ------------------------------------------------------------------ #
    def _run_loop(self) -> None:
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._queue = asyncio.Queue()
        self._brightness_event = asyncio.Event()
        self._reconnect_event = asyncio.Event()
        self._stop_event = asyncio.Event()
        try:
            self._loop.run_until_complete(self._main())
        finally:
            try:
                self._loop.close()
            except Exception:
                pass

    async def _main(self) -> None:
        self._connect_task = asyncio.create_task(self._connect_forever())
        self._brightness_task = asyncio.create_task(self._brightness_flusher())
        try:
            await self._worker()
        finally:
            if self._connect_task is not None:
                self._connect_task.cancel()
            if self._brightness_task is not None:
                self._brightness_task.cancel()

    async def _worker(self) -> None:
        while True:
            item = await self._queue.get()
            if item is None:
                return
            cmd, args = item
            try:
                if cmd == "set_color":
                    await self._do_set_color(*args)
                elif cmd == "set_brightness":
                    await self._do_set_brightness(*args)
                elif cmd == "on":
                    await self._do_on()
                elif cmd == "off":
                    await self._do_off()
                elif cmd == "party_start":
                    await self._do_party_start(*args)
                elif cmd == "party_start_bass":
                    await self._do_party_start_bass(*args)
                elif cmd == "party_stop":
                    await self._do_party_stop()
            except Exception as e:
                print(f"[lamp] ошибка {cmd}: {e}")
                self.status.emit(f"Ошибка: {e}")

    # ------------------------------------------------------------------ #
    async def _connect_forever(self) -> None:
        while not self._stop_event.is_set():
            if not self._connected:
                try:
                    self._lamp = LotusLamp(verbose=False)
                    await self._lamp.connect()
                    self._connected = True
                    print("[lamp] подключено (постоянное)")
                    self.status.emit("Лента подключена")
                    self._reconnect_event.clear()
                except Exception as e:
                    print(f"[lamp] connect error: {e}")
                    self._lamp = None
                    self._connected = False
                    self.status.emit(f"Лента не найдена: {e}")
                    try:
                        await asyncio.wait_for(
                            self._reconnect_event.wait(), timeout=2.0
                        )
                    except asyncio.TimeoutError:
                        pass
                    continue
            else:
                try:
                    await asyncio.wait_for(
                        self._reconnect_event.wait(), timeout=5.0
                    )
                except asyncio.TimeoutError:
                    try:
                        if self._lamp is not None:
                            await self._lamp.set_brightness(
                                self._last_brightness
                            )
                    except Exception as e:
                        print(f"[lamp] ping error: {e}")
                        await self._mark_disconnected()
                        continue

    async def _mark_disconnected(self) -> None:
        self._connected = False
        try:
            if self._lamp is not None:
                await self._lamp.disconnect()
        except Exception:
            pass
        self._lamp = None
        self._reconnect_event.set()

    async def _disconnect(self) -> None:
        self._connected = False
        if self._lamp is not None:
            try:
                await self._lamp.disconnect()
            except Exception:
                pass
        self._lamp = None

    # ------------------------------------------------------------------ #
    async def _brightness_flusher(self) -> None:
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(self._brightness_event.wait(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            self._brightness_event.clear()
            await asyncio.sleep(0.12)
            if self._pending_brightness is None:
                continue
            value = self._pending_brightness
            self._pending_brightness = None
            if not self._connected or self._lamp is None:
                continue
            try:
                await self._lamp.set_brightness(value)
            except Exception as e:
                print(f"[lamp] brightness flush error: {e}")
                await self._mark_disconnected()

    # ------------------------------------------------------------------ #
    async def _do_set_color(self, rgb: tuple[int, int, int]) -> None:
        self._last_color = rgb
        if self._party_on:
            return
        if not self._connected or self._lamp is None:
            self.status.emit("Нет соединения")
            return
        try:
            await self._lamp.set_rgb(*rgb)
            self.status.emit(f"Цвет: {rgb}")
        except Exception as e:
            self.status.emit(f"Ошибка цвета: {e}")
            await self._mark_disconnected()

    async def _do_set_brightness(self, value: int) -> None:
        value = max(0, min(100, value))
        self._last_brightness = value
        if self._party_on:
            return
        self._pending_brightness = value
        if self._brightness_event is not None:
            self._brightness_event.set()

    async def _do_on(self) -> None:
        if self._party_on:
            await self._do_party_stop()
        if not self._connected or self._lamp is None:
            self.status.emit("Нет соединения")
            return
        try:
            power_on = getattr(self._lamp, "power_on", None)
            if callable(power_on):
                await power_on()
            else:
                await self._lamp.set_rgb(*self._last_color)
                await self._lamp.set_brightness(self._last_brightness)
            self.status.emit("Включено")
        except Exception as e:
            try:
                await self._lamp.set_rgb(*self._last_color)
                await self._lamp.set_brightness(self._last_brightness)
                self.status.emit("Включено")
            except Exception as e2:
                self.status.emit(f"Ошибка включения: {e2}")
                await self._mark_disconnected()

    async def _do_off(self) -> None:
        if self._party_on:
            await self._do_party_stop()
        if not self._connected or self._lamp is None:
            self.status.emit("Нет соединения")
            return
        try:
            await self._lamp.power_off()
            self.status.emit("Выключено")
        except Exception as e:
            self.status.emit(f"Ошибка выключения: {e}")
            await self._mark_disconnected()

    # ------------------------------------------------------------------ #
    async def _do_party_start(self, accent: tuple[int, int, int]) -> None:
        self._party_accent = accent
        if self._party_on:
            return
        if not self._connected or self._lamp is None:
            self.status.emit("Нет соединения")
            return
        self._party_on = True
        self.party_state_changed.emit(True)
        self._party_task = asyncio.create_task(self._party_loop_bpm())
        self.status.emit("Party ON (BPM)")

    async def _do_party_start_bass(self, accent):
        self._party_accent = accent
        if self._party_on:
            print("[party_bass] уже включено")
            return
        if not self._connected or self._lamp is None:
            self.status.emit("Нет соединения")
            print("[party_bass] нет соединения")
            return
        self._party_on = True
        self.party_state_changed.emit(True)
        self._party_task = asyncio.create_task(self._party_loop_bass())
        self.status.emit("Party ON (bass)")
        print("[party_bass] стартовал")

    async def _do_party_stop(self) -> None:
        if not self._party_on:
            return
        self._party_on = False
        if self._party_task is not None:
            self._party_task.cancel()
            try:
                await self._party_task
            except (asyncio.CancelledError, Exception):
                pass
            self._party_task = None
        self.party_state_changed.emit(False)
        self.status.emit("Party OFF")
        if self._connected and self._lamp is not None:
            try:
                await self._lamp.set_rgb(*self._last_color)
                await self._lamp.set_brightness(self._last_brightness)
            except Exception:
                pass

    async def _stop_party(self) -> None:
        if self._party_on:
            await self._do_party_stop()

    async def _party_loop_bpm(self) -> None:
        phase = 0.0
        bpm = 120.0
        dt = 0.1
        try:
            while self._party_on:
                phase = (phase + dt * (bpm / 60.0)) % 1.0
                wave = 0.5 - 0.5 * math.cos(phase * 2.0 * math.pi)
                bright = int(40 + 60 * wave)
                try:
                    if self._lamp is not None and self._connected:
                        await self._lamp.set_rgb(*self._party_accent)
                        await self._lamp.set_brightness(bright)
                except Exception as e:
                    print(f"[party_bpm] ошибка: {e}")
                    self._party_on = False
                    self.party_state_changed.emit(False)
                    await self._mark_disconnected()
                    return
                await asyncio.sleep(dt)
        except asyncio.CancelledError:
            raise

    async def _party_loop_bass(self) -> None:
        dt = 0.08
        smooth_bright = self._last_brightness
        try:
            while self._party_on:
                bass = 0.0
                if self._analyzer is not None:
                    try:
                        bass = float(self._analyzer.get_bass())
                    except Exception:
                        bass = 0.0
                bass = max(0.0, min(1.0, bass))

                target = int(40 + 60 * bass)

                diff = target - smooth_bright
                step = diff * 0.15
                if abs(step) < 1.0:
                    step = 1.0 if diff > 0 else (-1.0 if diff < 0 else 0.0)
                smooth_bright += step
                smooth_bright = max(0.0, min(100.0, smooth_bright))
                bright = int(smooth_bright)

                # --- ДИАГНОСТИКА: добавь эту строку ---
                print(f"[party_bass] accent={self._party_accent}, "
                      f"bright={bright}, bass={bass:.2f}")

                try:
                    if self._lamp is not None and self._connected:
                        await self._lamp.set_rgb(*self._party_accent)
                        await self._lamp.set_brightness(bright)
                except Exception as e:
                    print(f"[party_bass] ошибка: {e}")
                    self._party_on = False
                    self.party_state_changed.emit(False)
                    await self._mark_disconnected()
                    return
                await asyncio.sleep(dt)
        except asyncio.CancelledError:
            raise
        


    # ------------------------------------------------------------------ #
    #  Публичные методы (из GUI-потока)                                  #
    # ------------------------------------------------------------------ #
    def _put(self, cmd: str, args: tuple = ()) -> None:
        if self._loop is None or self._queue is None:
            return
        try:
            asyncio.run_coroutine_threadsafe(
                self._queue.put((cmd, args)), self._loop
            )
        except Exception as e:
            print(f"[lamp] queue error: {e}")

    def set_analyzer(self, analyzer) -> None:
        self._analyzer = analyzer

    def set_color(self, rgb: tuple[int, int, int]) -> None:
        self._put("set_color", (rgb,))

    def set_brightness(self, value: int) -> None:
        self._put("set_brightness", (value,))

    def power_on(self) -> None:
        self._put("on")

    def power_off(self) -> None:
        self._put("off")

    def party_start(self, accent: tuple[int, int, int]) -> None:
        self._put("party_start", (accent,))

    def party_start_bass(self, accent: tuple[int, int, int]) -> None:
        self._put("party_start_bass", (accent,))

    def party_stop(self) -> None:
        self._put("party_stop")

    def set_party_accent(self, accent: tuple[int, int, int]) -> None:
        self._party_accent = accent

    def is_party_on(self) -> bool:
        return self._party_on

    def is_connected(self) -> bool:
        return self._connected