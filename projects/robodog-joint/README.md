[![LianTech · hw-lab](../../assets/brand/strip.jpg)](../../README.md)

# robodog-joint

Плата привода робота `../robodog/`: FOC одного мотора 5010, 3S, до 18 А, CAN 1 Мбит/с, энкодер на оси мотора.

| Поле | Значение |
|---|---|
| Ревизия | A |
| Статус | схема готова; трассировки нет; у 10 деталей не проверены datasheet |
| МК | AT32M412CBT7 (операционные усилители внутри) |
| Мост | DRV8300DPWR + 6 × AON6354, шунты 5 мОм в нижних плечах |
| Датчик стопы | J3 — [`robodog-foot`](../robodog-foot/), нужен только на коленных платах |
| Прошивка | `../robodog/firmware/joint/core` — ядро; порт под AT32M412 не написан |

```sh
python3 gen_schematic.py
../../hw erc robodog-joint
../../hw bom robodog-joint
```

- `docs/requirements.md` — требования, открытые вопросы
- `docs/calculations.md` — измерение тока, питание, потери
