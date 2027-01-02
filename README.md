<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/banner-dark.jpg">
    <img src="assets/brand/banner.jpg" alt="LianTech hw-lab — открытая электроника и робототехника" width="100%">
  </picture>
</p>

<p align="center">
  <a href="https://github.com/Orange-hanter/hw-lab/actions/workflows/ci.yml"><img src="https://github.com/Orange-hanter/hw-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/KiCad-10-17124B" alt="KiCad 10">
  <img src="https://img.shields.io/badge/Python-3.10%2B-1C78C4" alt="Python 3.10+">
  <a href="LICENSE"><img src="https://img.shields.io/badge/%D0%B6%D0%B5%D0%BB%D0%B5%D0%B7%D0%BE-CERN--OHL--P--2.0-C2371A" alt="CERN-OHL-P-2.0"></a>
  <a href="LICENSES/MIT.txt"><img src="https://img.shields.io/badge/%D0%BA%D0%BE%D0%B4-MIT-C2371A" alt="MIT"></a>
</p>

**hw-lab** — открытые платы и устройства LianTech и инструменты, которыми они сделаны. Схемы и часть плат
генерируются кодом, проверяются одной командой и готовятся к ревью человеком или ИИ-агентом.

*Open hardware by LianTech: KiCad 10 boards, a printed quadruped robot, and the Python tools that generate and
check them. Documentation is in Russian; hardware is CERN-OHL-P-2.0, code is MIT.*

> [!IMPORTANT]
> Ни одна плата ещё не изготовлена и не измерена. Перед заказом прочитайте `docs/` проекта: там расчёты,
> допущения и открытые вопросы.

## Проекты

<table>
  <tr>
    <td colspan="2" align="center">
      <a href="projects/robodog/"><img src="projects/robodog/docs/card.jpg" alt="robodog" width="62%"></a><br>
      <b><a href="projects/robodog/">robodog</a></b> — четвероногий робот 3,49 кг на 8 приводах своего изготовления, смета $342<br>
      <sub>CAD с чертежами · симуляция ходьбы в MuJoCo · ядра прошивок</sub>
    </td>
  </tr>
  <tr>
    <td colspan="2" align="center">
      <a href="projects/roboarm/"><img src="projects/roboarm/docs/card.jpg" alt="roboarm" width="62%"></a><br>
      <b><a href="projects/roboarm/">roboarm</a></b> — роборука 6 степеней свободы со схватом на хобби-серво, вылет 325 мм, смета ≈$166<br>
      <sub>CAD с чертежами · сенсорные пальцы · симуляция в MuJoCo · прошивка ESP32 · учебный курс</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <a href="projects/drill-press/"><img src="projects/drill-press/docs/card.jpg" alt="drill-press"></a><br>
      <b><a href="projects/drill-press/">drill-press</a></b> — сверлильная головка на стойку из шуруповёрта 18 В, смета $373<br>
      <sub>CAD с чертежами · Raspberry Pi Pico · резьба М3–М8 · прошивка с тестами</sub>
    </td>
    <td width="50%" align="center">
      <a href="projects/drill-press-ctl/"><img src="projects/drill-press-ctl/docs/card.jpg" alt="drill-press-ctl"></a><br>
      <b><a href="projects/drill-press-ctl/">drill-press-ctl</a></b> — плата управления станком, 110 × 90 мм<br>
      <sub>аварийный стоп без участия прошивки · схема, PCB</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <a href="projects/pt100-4-20-mcu/"><img src="projects/pt100-4-20-mcu/docs/card.jpg" alt="pt100-4-20-mcu"></a><br>
      <b><a href="projects/pt100-4-20-mcu/">pt100-4-20-mcu</a></b> — Pt100 → 4–20 мА, цифровой, Ø44 мм<br>
      <sub>ADS1220 + PY32F002A + XTR115 · схема, PCB, прошивка</sub>
    </td>
    <td width="50%" align="center">
      <a href="projects/pt100-4-20-head/"><img src="projects/pt100-4-20-head/docs/card.jpg" alt="pt100-4-20-head"></a><br>
      <b><a href="projects/pt100-4-20-head/">pt100-4-20-head</a></b> — Pt100 → 4–20 мА в головку датчика формы B<br>
      <sub>XTR105 · двухступенчатая защита · схема, PCB</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <a href="projects/pt100-4-20/"><img src="projects/pt100-4-20/docs/card.jpg" alt="pt100-4-20"></a><br>
      <b><a href="projects/pt100-4-20/">pt100-4-20</a></b> — Pt100 → 4–20 мА, 54 × 34 мм<br>
      <sub>XTR105 · 2 слоя · схема, PCB</sub>
    </td>
    <td align="center">
      <a href="projects/power-dist-lv/"><img src="projects/power-dist-lv/docs/card.jpg" alt="power-dist-lv"></a><br>
      <b><a href="projects/power-dist-lv/">power-dist-lv</a></b> — питание 9–30 В + АКБ 4S, 4 выхода 3,3/5 В<br>
      <sub>STM32G0B1 · CAN FD · eFuse на каждом выходе · схема, PCB</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <a href="projects/di-8ch-stm32/"><img src="projects/di-8ch-stm32/docs/card.jpg" alt="di-8ch-stm32"></a><br>
      <b><a href="projects/di-8ch-stm32/">di-8ch-stm32</a></b> — 8 входов 24 В с развязкой, Modbus TCP и RTU<br>
      <sub>STM32F103 + W5500 · IEC 61131-2 тип 1 · схема, PCB</sub>
    </td>
    <td align="center">
      <a href="projects/di-8ch-din/"><img src="projects/di-8ch-din/docs/card.jpg" alt="di-8ch-din"></a><br>
      <b><a href="projects/di-8ch-din/">di-8ch-din</a></b> — модуль 8 входов 24 В на DIN-рейку, 23,6 мм<br>
      <sub>ISO1212 · STM32G0B1 · Modbus TCP и RTU, три домена развязки · схема, PCB, корпус</sub>
    </td>
  </tr>
  <tr>
    <td align="center">
      <a href="projects/stack-psu/"><img src="projects/stack-psu/docs/card.jpg" alt="stack-psu"></a><br>
      <b><a href="projects/stack-psu/">stack-psu</a></b> — изолированное питание стека модулей и шина между платами<br>
      <sub>10–30 В → 5 и 3,3 В, 10 Вт · развязка 1500 В DC · TPS26600, INA226 · CAN FD · схема, PCB</sub>
    </td>
    <td align="center">
      <a href="projects/di-8ch-stack/"><img src="projects/di-8ch-stack/docs/card.jpg" alt="di-8ch-stack"></a><br>
      <b><a href="projects/di-8ch-stack/">di-8ch-stack</a></b> — 8 входов 24 В, модуль для стека<br>
      <sub>ISO1212 · STM32G0B1 · Modbus TCP и RTU, CAN FD по шине · схема, PCB</sub>
    </td>
  </tr>
</table>

Плата 14 × 10 мм [`roboarm-touch`](projects/roboarm-touch/) — датчик в палец роборуки, схема и PCB.
Плата 10 × 15 мм [`robodog-foot`](projects/robodog-foot/) — оптический датчик касания в стопу робособаки, схема и PCB.
Плата 60 × 66 мм [`robodog-power`](projects/robodog-power/) — узел питания робособаки: защита 3S, ключ моторов с кнопкой STOP, 5 В 3 А, порт модуля, схема и PCB.

Только схемы: [`power-dist`](projects/power-dist/) — распределение питания с выходами 3,3–24 В,
[`robodog-joint`](projects/robodog-joint/) — FOC-драйвер привода робота,
[`roboarm-ctrl`](projects/roboarm-ctrl/) — контроллер роборуки, [`example-led`](projects/example-led/) — пример
генерации. Состояние каждой платы — в [реестре](projects/INDEX.md).

## Быстрый старт

```bash
git clone https://github.com/Orange-hanter/hw-lab.git && cd hw-lab
./hw setup                   # один раз на клон: git-хук и настройки
./hw new my-board            # projects/my-board из шаблона, свежие UUID
./hw check my-board          # ERC + DRC (с паритетом схема↔плата) + BOM против lib/parts.csv
./hw ai-pack my-board        # build/ai-pack.md: требования, компоненты, цепи по выводам, ERC/DRC — для ревью ИИ
./hw export my-board         # build/fab-revA/: PDF схемы, netlist, BOM, gerbers+drill zip, pos, STEP
```

Нужны `kicad-cli` (KiCad 10) и Python ≥ 3.10, сторонних пакетов нет. Путь к `kicad-cli`: переменная
`KICAD_CLI`, иначе `PATH`, иначе бандл в `/Applications/KiCad`.

## Как это устроено

```mermaid
flowchart LR
  REQ[требования] --> GEN["gen_schematic.py<br/>tools/kisch"] --> SCH[.kicad_sch]
  SCH --> CHK{{./hw check}} --> PACK[ai-pack.md] --> REV[ревью<br/>человек или ИИ]
  REV -- правки --> GEN
  REV --> PCB["gen_pcb.py + Freerouting<br/>tools/kipcb"] --> CHK2{{./hw check}} --> FAB["./hw export<br/>пакет для фабрики"]
  classDef n fill:#F3EBD9,stroke:#17124B,color:#17124B
  classDef c fill:#17124B,stroke:#17124B,color:#F3EBD9
  classDef f fill:#C2371A,stroke:#C2371A,color:#ffffff
  class REQ,GEN,SCH,PACK,REV,PCB n
  class CHK,CHK2 c
  class FAB f
```

| Путь | Что там |
|---|---|
| [`projects/`](projects/INDEX.md) | платы и устройства: исходники KiCad, генераторы, прошивки, расчёты в `docs/` |
| [`lib/`](lib/README.md) | свои символы и футпринты, `parts.csv` — база компонентов: MPN, футпринт, LCSC, статус |
| [`templates/board/`](templates/board/) | шаблон платы: правила DRC, текстовые переменные, подключённые библиотеки |
| `tools/hw.py` (`./hw`) | CLI: new, erc, drc, bom, check, pcb, route, export, ai-pack, setup |
| [`tools/kisch/`](tools/kisch/README.md) | генератор схем: координаты выводов берутся из библиотек KiCad, провод не может промахнуться мимо вывода |
| `tools/kipcb/` | генератор плат и трассировка через Freerouting |
| [`assets/brand/`](assets/brand/README.md), `tools/brand/` | фирменный стиль и его генератор: логотипы, узоры, рисунки, логотип для шелкографии |
| [`ai/`](ai/workflow.md) | процесс работы с ИИ, промпты ревью, чек-листы |
| [`docs/conventions.md`](docs/conventions.md) | имена цепей, обозначения, поля символов, ревизии |

Схему можно рисовать и руками в Eeschema. Код удобнее для повторяющихся каналов и для ИИ-агента: он правит
`gen_schematic.py`, а не `.kicad_sch`.

**Что ИИ не решает:** выбор компонентов по наличию и жизненному циклу, clearance/creepage и сертификация,
RF-согласование, surge/ESD, тепловой расчёт, финальная трассировка. ИИ готовит вопросы и проверки, решение
подтверждается datasheet, расчётом, измерением.

## Тяжёлые файлы

В git лежат только исходники и то, что нужно для чтения проекта. Модели SolidCraft и пакеты для производства —
в [релизах](https://github.com/Orange-hanter/hw-lab/releases). Хук из `./hw setup` и CI не пропускают файлы сверх
лимита, лимиты — в `tools/git/check_files.py`.

## Участие

Ошибка в схеме, расчёте или распиновке — самый полезный issue: укажите плату, узел и страницу datasheet.
Порядок правок — в [CONTRIBUTING.md](CONTRIBUTING.md).

## Лицензии

| Что | Лицензия |
|---|---|
| Схемы, платы, механика, библиотека, документация | [CERN-OHL-P-2.0](LICENSE) |
| Код: инструменты, генераторы, симуляция, прошивки | [MIT](LICENSES/MIT.txt) |
| Заголовки Arm CMSIS / Puya в `firmware/vendor/` | [Apache-2.0](LICENSES/Apache-2.0.txt) / [BSD-3-Clause](LICENSES/BSD-3-Clause.txt) |
| Шрифты Jost и Golos Text в `assets/brand/fonts/` | [SIL OFL 1.1](LICENSES/OFL-1.1.txt) |
| Логотип, имя LianTech, иллюстрации, рамка чертежа | [все права сохранены](LICENSES/LicenseRef-LianTech-Brand.txt), в форках можно оставить |

Обе основные лицензии разрешают коммерческое использование и закрытые производные при сохранении уведомлений.
Соответствие файлов и лицензий — в `REUSE.toml`. Символы и футпринты из стандартных библиотек KiCad внутри
проектов остаются под [лицензией KiCad](https://www.kicad.org/libraries/license/): CC-BY-SA 4.0 с исключением для
готовых устройств.

Проект предоставляется без гарантий: соответствие нормам безопасности и пригодность проверяет тот, кто собирает.

<p align="center">
  <img src="assets/brand/footer.jpg" alt="LianTech" width="100%">
</p>
