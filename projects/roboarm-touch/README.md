[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# roboarm-touch

Датчик в палец руки [`roboarm`](../roboarm/): трёхосный датчик Холла TMAG5273 смотрит на магнит под мягкой накладкой. Нажатие
приближает магнит, сдвиг наклоняет его. Две одинаковые платы на одной шине I²C.

| Поле | Значение |
|---|---|
| Ревизия | A |
| Статус | схема и разводка готовы; не изготовлена и не измерена |
| Размеры | 14 × 10 × 0,8 мм, 2 слоя; чувствительный элемент — в центре платы |
| Левый палец | TMAG5273A1, адрес 0x35 |
| Правый палец | TMAG5273B1, адрес 0x22 |
| Кабель | W1 SCL, W2 GND, W3 SDA, W4 3,3 В — пайка к площадкам, дальше J6 на [`roboarm-ctrl`](../roboarm-ctrl/) |
| Прошивка | [`../roboarm/firmware/components/finger_touch`](../roboarm/firmware/components/finger_touch/) |

```sh
python3 gen_schematic.py
../../hw pcb roboarm-touch       # разводка из gen_pcb.py
../../hw check roboarm-touch
../../hw export roboarm-touch
```

Размер платы и место микросхемы берутся из `../roboarm/mech/dims.py`. Сила из поля — `../roboarm/mech/touch.py`.

- `docs/requirements.md` — требования, выбор, открытые вопросы
