#!/usr/bin/env python3
"""Sheet 1 - analog 2-wire 4-20 mA transmitter on XTR105: loop, output stage, protection."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit

W, H = 1500, 1110
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out")
C = json.load(open(os.path.join(OUT, "calc.json")))


def build(pal):
    d = kit.Drw(W, H, pal)
    d.text(40, 46, "Pt100 → 4–20 мА · Лист 1: двухпроводный преобразователь на XTR105", "ttl")
    d.text(40, 72, "Петля, выходной каскад, защита. Диапазон −50…+150 °C, 24 В, R_L 250 Ω. Сеть датчика — лист 2.", "tm")

    # ---------------- loop source ----------------
    d.line(110, 220, 110, 420)
    d.line(110, 444, 110, 640)
    d.line(78, 420, 142, 420, "w", 3)       # battery + plate (long)
    d.line(92, 444, 128, 444, "w", 3)       # battery - plate (short)
    d.text(152, 404, "V_PS 24 В", "tb")
    d.text(152, 426, "±10 %; рабочий диапазон 7.5…36 В", "tm")
    d.line(110, 220, 200, 220)              # top rail
    d.res_h(200, 280, 220)
    d.line(280, 220, 360, 220)
    d.text(240, 196, "R_L 250 Ω", "tb", "middle")
    d.text(240, 262, "вход АИ ПЛК", "tm", "middle")
    d.dot(310, 220)
    d.line(310, 220, 310, 300)
    d.text(310, 326, "V_O", "tb", "middle")
    d.text(310, 344, "1…5 В", "tm", "middle")
    d.line(110, 640, 360, 640)              # bottom rail
    d.dot(110, 640)
    d.gnd(110, 640)
    d.text(40, 700, "GND / источник петли", "tm")
    # connector J1
    d.term(360, 220); d.term(360, 640)
    d.text(350, 206, "J1.1 (+)", "t9", "end")
    d.text(350, 668, "J1.2 (−)", "t9", "end")

    # ---------------- protection (optional) ----------------
    d.line(366, 220, 400, 220)
    d.line(366, 640, 400, 640)
    d.rect(400, 140, 160, 600, "w2")
    d.text(480, 330, "ЗАЩИТА", "h", "middle")
    d.text(480, 360, "D1…D4 — мост MB6S", "tb", "middle")
    d.text(480, 382, "обратная полярность", "tm", "middle")
    d.text(480, 404, "ΔV ≈ 1.4 В", "ts", "middle")
    d.text(480, 512, "TVS SMBJ33CA", "tb", "middle")
    d.text(480, 534, "между клеммами J1", "tm", "middle")
    d.text(480, 556, "(V_PS ≤ 26 В)", "tm", "middle")
    d.text(480, 604, "C2 10 нФ (опц.)", "tm", "middle")
    d.text(420, 214, "in+", "t9"); d.text(420, 656, "in−", "t9")
    d.text(540, 214, "out+", "t9", "end"); d.text(540, 656, "out−", "t9", "end")

    # ---------------- rails after protection ----------------
    d.line(560, 220, 840, 220)              # V+ rail
    d.line(560, 640, 600, 640)              # return rail
    d.dot(600, 640)
    d.dot(600, 220, 4.2)

    # C1  (V+ -> IO node, vertical bus at x=600)
    d.line(600, 220, 600, 400)
    t, b = d.cap_v(600, 410)
    d.line(600, b, 600, 640)
    d.text(622, 398, "C1", "tb")
    d.text(622, 416, "10 нФ", "tm")

    # Q1
    c, e = d.npn(650, 348)                  # c=(676,316) e=(676,380)
    d.line(c[0], c[1], c[0], 220); d.dot(c[0], 220)
    d.line(e[0], e[1], e[0], 430)
    d.poly([(700, 348), (700, 370), (650, 348)])
    d.dot(650, 348)
    d.text(686, 205, "Q1  FCX690B (SOT-89)", "tb")
    # E / IO node
    d.line(600, 430, 760, 430); d.dot(600, 430); d.dot(676, 430)
    d.line(760, 490, 600, 490); d.dot(600, 490)
    d.line(760, 370, 700, 370)

    # ---------------- U1 ----------------
    d.rect(760, 300, 320, 460, "bd", 6)
    d.text(930, 340, "U1  XTR105", "h", "middle")
    d.text(905, 360, "4–20 мА · 2×800 мкА · линеаризация", "tm", "middle")
    # top pin V+
    d.line(820, 220, 820, 300); d.dot(820, 220)
    d.pin(820, 300, "V+ (10)", "T")
    # left pins
    for y, nm in ((370, "B (9)"), (430, "E (8)"), (490, "IO (7)"),
                  (600, "VREG (11)"), (670, "IRET (6)")):
        d.pin(760, y, nm, "L")
    d.line(760, 600, 724, 600)
    d.line(718, 594, 730, 606, "w2"); d.line(718, 606, 730, 594, "w2")
    d.text(716, 604, "NC", "t9", "end")
    d.poly([(760, 670), (700, 670), (700, 760)])
    d.flag(700, 760, "IRET", "(лист 2)")
    # right pins -> nets to sheet 2
    rpins = [(360, "IR1 (1)", "IR1"), (420, "VIN+ (13)", "VIN+"), (480, "VLIN (12)", "VLIN"),
             (540, "VIN− (2)", "VIN−"), (600, "IR2 (14)", "IR2")]
    for y, nm, net in rpins:
        d.pin(1080, y, nm, "R")
        d.line(1080, y, 1150, y)
        d.flag(1150, y, net, "(лист 2)")
    # RG
    d.pin(1080, 680, "RG (4)", "R"); d.pin(1080, 730, "RG (3)", "R")
    d.line(1080, 680, 1150, 680); d.line(1150, 730, 1080, 730)
    d.res_v(1150, 680, 730)
    d.text(1174, 696, "RG", "tb")
    d.text(1174, 716, "158 Ω + TR2 10 Ω", "ts")
    d.text(1174, 734, "0.1 %, 25 ppm/K", "tm")

    # ---------------- notes ----------------
    lines = [
        ("• V+ (10) относительно IO (7): 7.5…36 В; при 20 мА держать ≥ 7.5 В", "ts"),
        ("• I_O = 4 мА + 40·V_IN / RG;  V_IN = V(13) − V(2);  I_O(0) = 4 мА ± 25 мкА", "ts"),
        ("• Q1: V_CEO ≥ 45 В, β ≥ 40, P ≤ 0.53 Вт (36 В, R_L 100 Ω) → SOT-89 / TO-126", "ts"),
        ("• C1 10 нФ — вплотную к выводам 10 и 7", "ts"),
        ("• Мост D1…D4: −1.4 В → V_PS,min = 7.5 + 1.4 + 0.02·R_L = 13.9 В (R_L = 250 Ω)", "ts"),
        ("• Без моста (диод в плюсе): V_PS,min = 7.5 + 0.7 + 0.02·R_L = 13.2 В", "ts"),
        ("• Допустимый R_L ≤ (V_PS − 8.9 В) / 0.02 А; при 24 В: 755 Ω", "ts"),
        ("• TVS: SMBJ33CA при V_PS = 24 В (±10 %). При 36 В — TVS с V_WM ≥ 36 В", "ts"),
        ("• Обрыв RTD → 2.2 мА (выв. 1, 3) или 27 мА (выв. 2); КЗ → 4 мА. Вне 4…20 мА", "ts"),
        ("• Суммарная ошибка после подстройки: 0.01 % нач. + 0.37 % дрейф (20 K)", "ts"),
        ("• Без подстройки: −0.37 % FS (округление RG, RZ) → см. отчёт-HTML", "ts"),
    ]
    kit.notes_box(d, 800, 790, 670, lines, title="Заметки к листу 1", lh=20, pad=14)

    # bottom-left summary box
    lines2 = [
        ("Диапазон:            −50…+150 °C", "ts"),
        ("R_Z = R(−50 °C):        80.306 Ω", "ts"),
        ("R_2 = R(+150 °C):      157.325 Ω", "ts"),
        ("V_FS = 0.8 мА·ΔR:        61.62 мВ", "ts"),
        ("R_G (лист 2):           158.76 Ω", "ts"),
        ("I_O = 4 + 16·(T+50)/200  мА", "ts"),
    ]
    kit.notes_box(d, 40, 790, 380, lines2, title="Ключевые числа", lh=20, pad=14)

    d.text(40, 1092, "Лист 1 из 3 · Pt100 → 4–20 мА · XTR105", "t9")
    d.text(1460, 1092, "24 В · 250 Ω · −50…+150 °C", "t9", "end")
    return d.svg()


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, pal in (("sheet1", kit.HEX),):
        svg = build(pal)
        open(os.path.join(OUT, name + ".svg"), "w").write(svg)
        print("wrote", name, len(svg))
