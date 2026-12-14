import asyncio
from lotus_lamp import LotusLamp

async def main():
    # Если конфиг сохранён в папке проекта, LotusLamp() подхватит его сам
    lamp = LotusLamp(verbose=True) 
    
    print("Подключаюсь к ленте...")
    await lamp.connect()
    print("Успешно подключено!")

    print("Включаю красный...")
    await lamp.set_rgb(255, 0, 0)
    await asyncio.sleep(1.5)

    print("Включаю синий...")
    await lamp.set_rgb(0, 0, 255)
    await asyncio.sleep(1.5)

    print("Выключаю...")
    await lamp.power_off()

    await lamp.disconnect()
    print("Готово.")

if __name__ == "__main__":
    asyncio.run(main())