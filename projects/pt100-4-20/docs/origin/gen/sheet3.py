#!/usr/bin/env python3
"""Sheet 3 - digital alternative: ADS124S08 + STM32G071 + XTR116 (block diagram)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

W, H = 1500, 1110
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")
C = json.load(open(os.path.join(OUT, "calc.json")))
D = C["digital"]; D2 = C["digital2"]


def arrow(d, x0, y0, x1, y1, cls="sig"):
    """straight arrow with head at (x1,y1)"""
    import math
    d.line(x0, y0, x1, y1, cls)
    ang = math.atan2(y1 - y0, x1 - x0)
    L = 13; a = math.radians(22)
    p1 = (x1 - L * math.cos(ang - a), y1 - L * math.sin(ang - a))
    p2 = (x1 - L * math.cos(ang + a), y1 - L * math.sin(ang + a))
    d.a.append(f'<path class="{"ja" if cls == "sig" else "j"}" d="M {x1:.1f} {y1:.1f} L {p1[0]:.1f} {p1[1]:.1f} L {p2[0]:.1f} {p2[1]:.1f} Z"/>')


def lines_block(d, x0, y, items, dx=16, lh=22):
    for i, (t, cls) in enumerate(items):
        d.text(x0 + dx, y + i * lh, t, cls)


def build(pal):
    d = kit.Drw(W, H, pal)
    d.text(40, 46, "Pt100 → 4–20 мА · Лист 3: цифровой вариант — АЦП + МК + XTR116", "ttl")
    d.text(40, 72, "Блок-схема. Диапазон, линеаризация (IEC 60751) и калибровка — в прошивке; точность задают ИОН/резисторы.", "tm")

    # ------------- row 1: RTD -> ADC -> MCU -------------
    d.rect(40, 210, 200, 230, "bd", 6)
    d.text(140, 244, "PT1  Pt100", "h", "middle")
    for i, t in enumerate(["3-проводный", "IEC 60751",
                           "−50…+150 °C", "80.306…157.325 Ω"]):
        d.text(140, 274 + i * 22, t, "ts" if i < 3 else "ts", "middle")
    d.text(140, 372, "R(T) = 100(1+At+Bt²)", "t9", "middle")
    d.text(140, 390, "A = 3.9083e-3, B = −5.775e-7", "t9", "middle")
    d.text(140, 416, "4 провода — тоже можно", "t9", "middle")

    d.rect(310, 210, 350, 230, "bd", 6)
    d.text(485, 244, "U2  ADS124S08", "h", "middle")
    lines_block(d, 310, 274, [
        ("24-бит ΔΣ, 12 входов, PGA 1…128 (×64)", "ts"),
        ("2 × IDAC 10 мкА…2 мА → по 250 мкА", "ts"),
        ("RREF 6.65 кΩ 0.1 % → VREF = 1.66 В", "ts"),
        ("диф. размах 19.3 мВ × 64 = 1.23 В (74 %)", "ts"),
        ("1 LSB = 16 мкК; 280 мкА; AVDD = 5 В", "ts"),
        ("SPI + CRC; детект обрыва/КЗ входа", "ts"),
        ("PGA, IDAC, ФНЧ — встроенные", "ts"),
    ], lh=22)

    d.rect(730, 210, 310, 230, "bd", 6)
    d.text(885, 244, "U3  STM32G071", "h", "middle")
    lines_block(d, 730, 274, [
        ("Cortex-M0+ 64 МГц, тактирование 2 МГц", "ts"),
        ("R → T: полином IEC 60751 / LUT", "ts"),
        ("фильтр 50/60 Гц (АЦП) + медиана 4", "ts"),
        ("2-точечная калибровка → EEPROM", "ts"),
        ("ЦАП 12 бит → DAC1_OUT1 (0…3.3 В)", "ts"),
        ("диагностика: обрыв, КЗ, watchdog", "ts"),
        ("SPI slave, SWD, UART", "ts"),
    ], lh=22)

    arrow(d, 240, 325, 306, 325)
    d.text(273, 316, "AIN0/1", "tb", "middle")
    d.text(273, 344, "3 пров.", "t9", "middle")
    arrow(d, 664, 325, 726, 325)
    d.text(695, 316, "SPI", "tb", "middle")
    d.text(695, 344, "4 МГц", "t9", "middle")

    # MCU -> down -> XTR116 (row 2, right to left)
    d.poly([(1050, 325), (1170, 325), (1170, 620), (1046, 620)])
    arrow(d, 1170, 620, 1044, 620)
    d.text(1182, 470, "ЦАП:", "tb")
    d.text(1182, 490, "0.66…3.3 В", "ts")
    d.text(1182, 508, "→ R_IN 16.5 кΩ", "ts")
    d.text(1182, 526, "→ I_IN 40…200 мкА", "ts")

    # ------------- row 2 -------------
    d.rect(730, 500, 310, 230, "bd", 6)
    d.text(885, 534, "U5  XTR116  +  Q1", "h", "middle")
    lines_block(d, 730, 564, [
        ("I_O = 100·I_IN; I_IN = V_DAC / R_IN (выв. 2)", "ts"),
        ("V_REG = 5 В → AVDD АЦП, LDO 3.3 В", "ts"),
        ("V_REF 4.096 В — не используется", "ts"),
        ("IRET (3) — возврат токов VREG/ЦАП", "ts"),
        ("V+ (7) / IO (4) — клеммы петли", "ts"),
        ("Q1: FCX690B, V_CEO ≥ 45 В", "ts"),
        ("V+ ≥ 7.5 В при 20 мА; 7.5…36 В", "ts"),
    ], lh=22)

    d.rect(310, 500, 350, 230, "bd", 6)
    d.text(485, 534, "Петля 4–20 мА и ПЛК", "h", "middle")
    lines_block(d, 310, 564, [
        ("V_PS 24 В ±10 %; рабочий 7.5…36 В", "ts"),
        ("R_L 250 Ω → V_O = 1…5 В в АИ ПЛК", "ts"),
        ("V_PS,min = 7.5 + 1.4 + 0.02·R_L = 13.9 В", "ts"),
        ("кабель 0.5 мм²: 7.0 км при 24 В / 250 Ω", "ts"),
        ("защита: мост MB6S (−1.4 В) + TVS", "ts"),
        ("обрыв → 2.2 / 27 мА; КЗ → 4 мА", "ts"),
        ("самонагрев RTD 0.10 мВт → < 0.05 °C", "ts"),
    ], lh=22)

    d.rect(40, 500, 200, 230, "w2", 6)
    d.text(140, 534, "Канал цифровой", "h", "middle")
    for i, t in enumerate(["Суммарный ток", "потребления:", "", "1.79 мА", "", "порог 3.5 мА", "→ запас 1.7 мА"]):
        d.text(140, 566 + i * 21, t, "tb" if t == "1.79 мА" else "ts", "middle")

    arrow(d, 726, 620, 664, 620)
    d.text(695, 610, "2 + Q1", "t9", "middle")
    arrow(d, 306, 620, 244, 620)
    d.text(275, 610, "J1", "t9", "middle")

    # ------------- notes -------------
    left = [
        ("• Ток петли = 100·I_IN: 4.000 мА ↔ I_IN 40 мкА ↔ V 0.66 В", "ts"),
        ("• 20.000 мА ↔ 200 мкА ↔ V 3.3 В; R_IN = 16.5 кΩ 0.1 %", "ts"),
        ("• ЦАП 12 бит: шаг 0.806 мВ = 4.88 мкА = 0.061 °C — ок", "ts"),
        ("• 16 бит (внешний ЦАП) — шаг 0.004 °C", "ts"),
        ("• Ратиометрия: IDAC 250 мкА питает RTD и RREF → дрейф", "ts"),
        ("  IDAC сокращается; остаётся TCR RREF 25 ppm/K", "ts"),
    ]
    kit.notes_box(d, 40, 780, 690, left, title="ЦАП → XTR116: пересчёт", lh=20, pad=14)

    mid = [
        ("• XTR116 I_Q (max)           0.30 мА", "ts"),
        ("• ADS124S08 (20 SPS)        0.28 мА", "ts"),
        ("• STM32G071 2 МГц (оценка)  0.50 мА", "ts"),
        ("• LDO + утечки               0.01 мА", "ts"),
        ("• 2 × IDAC 250 мкА           0.50 мА", "ts"),
        ("• R_IN (ЦАП, макс. 200 мкА)   0.20 мА", "ts"),
        ("• ИТОГО                     1.79 мА", "ts"),
        ("• запас до 4 мА:            2.2 мА", "ts"),
    ]
    kit.notes_box(d, 760, 780, 330, mid, title="Ток потребления", lh=20, pad=14)

    right = [
        ("• после 2-точечной калибровки: ±0.1 % FS", "ts"),
        ("• дрейф за 125 K: RREF 25 ppm/K + XTR116", "ts"),
        ("  20 ppm/K (тип) → ≈ 0.3…0.6 % FS", "ts"),
        ("• шум АЦП (20 SPS, PGA 64): < 0.01 °C", "ts"),
        ("• время цикла 20 SPS = 50 мс (+ фильтр)", "ts"),
        ("• точность без калибровки: ±0.3 %", "ts"),
        ("• ADS124S06 (6 каналов) дешевле — хватает", "ts"),
    ]
    kit.notes_box(d, 1120, 780, 340, right, title="Точность", lh=20, pad=14)

    d.text(40, 1092, "Лист 3 из 3 · Pt100 → 4–20 мА · цифровой вариант", "t9")
    return d.svg()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    svg = build(kit.HEX)
    open(os.path.join(OUT, "sheet3.svg"), "w").write(svg)
    print("wrote sheet3", len(svg))
