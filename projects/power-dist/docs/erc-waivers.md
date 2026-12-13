# Принятые предупреждения ERC

| Тип | Объекты | Почему допустимо |
|---|---|---|
| pin_to_pin Power output ↔ Power output | U501.17 (OUT) и U601.17 (OUT) на VSYS | намеренное ИЛИ двух источников; встречный ток блокируют сами eFuse (reverse current blocking, DS 8.3.6) и логика приоритета VIN. Правило понижено до warning в `power-dist.kicad_pro` (pin_map[8][8]), выставляется генератором |
