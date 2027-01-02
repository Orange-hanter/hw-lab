[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# roboarm-ctrl

Контроллер руки [`roboarm`](../roboarm/): ESP32, 7 серво 6 В с измерением тока каждого, аварийный останов без участия
прошивки, вход 12 В.

| Поле | Значение |
|---|---|
| Ревизия | A |
| Статус | схема готова; трассировки нет; у 6 позиций не прочитан datasheet |
| МК | ESP32-WROOM-32E, USB-C через CH340C |
| Импульсы | PCA9685, I²C 0x40 |
| Измерения | 3 × INA3221, I²C 0x41–0x43: 7 серво и вход 12 В |
| Пальцы | разъём J6: отдельная I²C к двум [`roboarm-touch`](../roboarm-touch/) |
| Ключ серво | AON6354, включён только при команде и замкнутом контакте останова |
| Прошивка | [`../roboarm/firmware`](../roboarm/firmware/) находит плату сама; без неё та же прошивка работает на модулях |

```sh
python3 gen_schematic.py
../../hw erc roboarm-ctrl
../../hw bom roboarm-ctrl
```

- `docs/requirements.md` — требования, подключение, открытые вопросы
- `docs/calculations.md` — токи, ключ, измерение, перезапуск
