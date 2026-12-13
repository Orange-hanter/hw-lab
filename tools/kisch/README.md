# kisch

Генератор `.kicad_sch` из Python. Перенесён из
`gateway-swarm-go/hardware/di-module-8ch/tools` (там им собраны обе платы DI-8CH: 194 нарушения
ERC рукописной схемы → 0).

Принцип: координаты руками не пишутся. Позиции выводов берутся из установленных
библиотек KiCad (`KICAD_SYMBOL_DIR`, по умолчанию бандл macOS), провода проводятся только между
точками `Comp.pin()`, кэш символов копируется из библиотеки дословно, UUID детерминированы.

Основные вызовы: `Sheet(...)`, `place`, `place_axis`, `stub_label`, `pin_power`, `power`,
`wire/route/elbow`, `subsheet`, `validate`, `write`. Пример — `projects/example-led/gen_schematic.py`.

`test_kisch.py` сверяет преобразование координат (поворот/зеркало) с netlist от самого
`kicad-cli`. Запускать после обновления KiCad: `TEST_LOCAL=1 python3 tools/kisch/test_kisch.py`
(нужен установленный KiCad).

Ограничения: только схема (PCB не генерирует), размещение — вручную по сетке 1.27 мм.
