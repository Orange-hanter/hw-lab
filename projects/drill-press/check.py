#!/usr/bin/env python3
"""Calculations of the drill press head. Prints what is wrong, exit 1 if anything is.

    check.py            checks, and that docs/calculations.md and docs/cost.md are up to date
    check.py --write    writes these two files
"""
import csv
import json
import sys
from math import hypot, pi
from pathlib import Path

import params as p

HERE = Path(__file__).resolve().parent
bad, doc = [], []


def num(v, n=1):
    s = f"{v:.{n}f}"
    return (s.rstrip("0").rstrip(".") if "." in s else s).replace(".", ",")


def need(ok, text):
    if not ok:
        bad.append(text)


def section(title, *lines):
    doc.extend([f"## {title}", "", *lines, ""])


def table(head, rows):
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(r) + " |" for r in rows)]


def limit(name, value, op, bound, unit, n=1):
    ok = value <= bound if op == "≤" else value >= bound
    need(ok, f"{name}: {num(value, n)} {unit}, needs {op} {num(bound, n)}")
    return [name, f"{num(value, n)} {unit}", f"{op} {num(bound, n)} {unit}"]


def electric(torque, rpm, gear):
    """Motor current, voltage and input power for this load at the spindle."""
    i = torque / (p.RATIO[gear] * p.GEAR_EFF * p.KE) + p.I0
    v = rpm * pi / 30 * p.RATIO[gear] * p.KE + p.R_M * i
    return i, v, i * v


# ------------------------------------------------------------------ torque
def torque():
    t1, t2 = p.spindle_torque(p.I_PEAK, 0), p.spindle_torque(p.I_PEAK, 1)
    c1, c2 = p.spindle_torque(p.I_CONT, 0), p.spindle_torque(p.I_CONT, 1)
    low, high = p.RPM_LOW * p.V_MOTOR_MAX / p.V_NAMEPLATE, p.RPM_HIGH * p.V_MOTOR_MAX / p.V_NAMEPLATE
    section("Момент и обороты", *table(["Ступень", "Передаточное", f"Момент при {num(p.I_PEAK)} А", f"при {num(p.I_CONT)} А длительно", "Обороты без нагрузки при 20 В"],
            [["1", num(p.RATIO[0]), f"{num(t1)} Н·м", f"{num(c1)} Н·м", num(low, 0)], ["2", num(p.RATIO[1]), f"{num(t2)} Н·м", f"{num(c2)} Н·м", num(high, 0)]]), "",
            f"Мотор: Ke = (18 − R·I0)/ω0 = {num(p.KE * 1000, 2)} мВ·с/рад, R = {num(p.R_M, 3)} Ом, I0 = {num(p.I0, 2)} А (кривая Johnson Electric 18 В). "
            f"В листе стоит и 8,298 мН·м/А по экстраполяции до остановки; момент посчитан по меньшему числу. КПД редуктора {num(p.GEAR_EFF * 100, 0)} % — допущение.", "",
            *table(["Звено", "Запас или нагрузка", "Требование"], [
                limit("Муфта D40, номинал к моменту", p.T_COUPLING / t1, "≥", 1.5, "×"),
                limit("Давление рёбер редуктора на полухомут", t1 * 1000 / (p.DONOR_BOX[0] + p.DONOR_LUG[1]) / (p.DONOR_LUG[1] * p.CLAMP_H), "≤", 10.0, "МПа"),
                limit("Трение стыков под 4 шпильками M5 (2,5 Н·м, µ 0,2)", 4 * 2.5 / (0.2 * 0.005) * 0.2 * p.ROD_PCD / 2000 / t1, "≥", 2.0, "×"),
                limit("Реверс: момент на резьбе патрона", p.TORQUE_REV_MAX, "≤", 8.0, "Н·м")]))


def cutting():
    rows = []
    for name, v, feed, kc, dmax in p.MATERIALS:
        for d in (dmax / 2, dmax):
            t = p.cutting_torque(kc, feed, d)
            rpm = min(p.RPM_MAX, 1000 * v / pi / d)
            gear = 0 if t > p.spindle_torque(p.I_CONT, 1) or rpm <= 0.9 * p.RPM_LOW * p.V_MOTOR_MAX / p.V_NAMEPLATE else 1
            if gear == 0:
                rpm = min(rpm, 0.9 * p.RPM_LOW * p.V_MOTOR_MAX / p.V_NAMEPLATE)
            i, u, w = electric(t, rpm, gear)
            thrust = 0.6 * kc * feed * d * d / 2
            need(i <= p.I_CONT and u <= p.V_MOTOR_MAX and w <= p.P_IN_MAX and thrust <= p.THRUST_MAX, f"{name} {d:g} mm: {i:.1f} A, {u:.1f} V, {w:.0f} W, {thrust:.0f} N")
            rows.append([name.capitalize(), num(d), num(feed * d, 2), num(rpm, 0), str(gear + 1), num(t, 2), num(i), num(w, 0), num(thrust, 0)])
    section("Сверление", "Момент M = Kc·f·d²/8, осевая сила 0,6·Kc·f·d/2. Kc и подачи — средние справочные для HSS, разброс ±30 %.", "",
            *table(["Материал", "Ø, мм", "Подача, мм/об", "об/мин", "Ступень", "M, Н·м", "Ток, А", "От блока, Вт", "Осевая, Н"], rows), "",
            f"Границы: ток длительно {num(p.I_CONT)} А, мотор {num(p.V_MOTOR_MAX)} В, {num(p.P_IN_MAX, 0)} Вт, подача рукой {num(p.THRUST_MAX, 0)} Н. Свыше Ø в таблице — сверлить по предварительному отверстию.")
    taps = []
    for d, pitch, t, rpm in p.TAPS:
        i, u, w = electric(t, rpm, 0)
        need(i <= p.I_PEAK, f"M{d}: {i:.1f} A")
        taps.append([f"M{d}×{num(pitch, 2)}", num(t), str(rpm), num(i), num(w, 0)])
    section("Резьба", "Прошивка разворачивает шпиндель, когда момент достигает указанного. Только ступень 1.", "", *table(["Резьба", "Предел, Н·м", "об/мин", "Ток, А", "Вт"], taps))


# ------------------------------------------------------------------ spindle
def spindle():
    d, e = p.SHAFT_D, 210e3
    inertia = pi * d**4 / 64
    lo = p.Z_BRG_LO + p.BRG_LO[2] / 2
    span = p.Z_BRG_UP + p.BRG_UP[2] / 2 - lo
    arm = lo - p.Z_FLANGE + p.CHUCK[1] + 40                 # tip of a drill 40 mm out of the chuck
    side = 50.0
    bend = side * arm**2 * (span + arm) / (3 * e * inertia)
    r_lo = side * (span + arm) / span
    fa, c, c0 = p.THRUST_MAX, p.BRG_LO[3], p.BRG_LO[4]
    load = 0.56 * r_lo + 1.15 * fa                           # Y for Fa/C0 = 0,27, SKF table for single row ball bearings
    hours = (c / load) ** 3 * 1e6 / 60 / 640
    static = c0 / (0.6 * r_lo + 0.5 * fa)
    section("Шпиндель и подшипники",
            f"Опоры через {num(span)} мм, вылет до вершины сверла {num(arm)} мм, вал Ø{num(d)}. Осевую силу сверления берёт нижний 6904 через заплечик корпуса; верхний 6004 поджат волновой шайбой.", "",
            *table(["Проверка", "Значение", "Требование"], [
                limit(f"Прогиб на вершине сверла от {num(side, 0)} Н вбок", bend, "≤", 0.05, "мм", 3),
                limit(f"Ресурс 6904 при {num(fa, 0)} Н и 640 об/мин", hours, "≥", 1000, "ч", 0),
                limit("Статический запас 6904", static, "≥", 2.0, "×")]), "",
            f"Рабочий зазор волновой шайбы {num(p.WAVE[3] - p.WAVE[2])} мм: если тянуть шпиндель вниз сильнее её усилия, он выйдет на эту величину. При сверлении сила направлена вверх.")
    f = hypot(p.THRUST_MAX, p.spindle_torque(p.I_PEAK, 0) * 2000 / p.NECK_D)
    section("Зажим в стойке",
            f"Осевая сила {num(p.THRUST_MAX, 0)} Н и момент вместе дают на шейке {num(f, 0)} Н касательной силы. При µ = 0,15 сталь/чугун по алюминию хомут должен прижимать с {num(f / 0.15 / 1000)} кН. "
            "Фланец корпуса лежит на хомуте сверху и вверх не держит, поэтому кольцо щитка ставится вплотную под хомут вторым упором. Это же усилие нужно любой дрели в этой стойке.")
    need(p.Z_BRG_LO + p.BRG_LO[2] + 2 <= p.GUARD_Z, "the guard ring squeezes the seat of the lower bearing")
    need(p.GUARD_Z + p.GUARD_H <= p.NECK_TOP - p.COLLAR_H, "the guard ring does not fit under the collar of the stand")
    need(p.DONOR_STUB <= p.ADAPTER_L - p.ADAPTER_WEB, "the thread of the donor is longer than the adapter")
    need(p.KTR[2] >= p.STROKE + 10, "the depth sensor is shorter than the stroke")


def power():
    i, peak = p.I_CONT, p.V_MOTOR_MAX / (p.R_M + p.R_BRAKE)
    w = (p.V_MOTOR_MAX - p.R_M * p.I0) / p.KE
    energy = 0.5 * (p.J_ROTOR + 1e-4 / p.RATIO[1] ** 2) * w**2
    section("Питание, нагрев, торможение", *table(["Проверка", "Значение", "Требование"], [
        limit("Предел прошивки к мощности блока", p.P_IN_MAX / p.P_PSU, "≤", 0.9, "×", 2),
        limit(f"Потери в обмотке при {num(i)} А", i * i * p.R_M, "≤", 30.0, "Вт"),
        limit("Ток через тормозной резистор в начале", peak, "≤", 30.0, "А"),
        limit("Энергия одного торможения", energy, "≤", 50.0, "Дж"),
        limit("Средняя мощность резистора, резьба раз в 5 с, два торможения", 2 * energy / 5, "≤", 25.0, "Вт"),
        limit("Шаг датчика глубины", p.DEPTH_SPAN / 4096, "≤", 0.05, "мм", 3)]), "",
        "Энергия торможения уходит в резистор через размыкающий контакт реле, блок питания её не видит. Погрешность датчика глубины ±0,3 % — около ±0,2 мм на полном ходе.")


def model():
    f = HERE / "build" / "cad.json"
    if not f.exists():
        return
    d = json.loads(f.read_text())                            # left by cad/build.py, macOS only
    need(d["head_g"] <= 3500, f"head {d['head_g']} g: too heavy for the spring of a stand")


def cost():
    rows = list(csv.DictReader((HERE / "bom.csv").open()))
    total = sum(float(r["qty"]) * float(r["usd"]) for r in rows)
    need(total <= 400, f"cost {total:.0f} USD")
    sure = sum(float(r["qty"]) * float(r["usd"]) for r in rows if not r["basis"].startswith("оценка"))
    out = ["# Стоимость", "", "Собирает `check.py` из `bom.csv`, руками не править. Стойка имеется и в сумму не входит.", ""]
    out += table(["Группа", "Позиция", "Обозначение", "Кол.", "USD", "Откуда цена"], [[r["group"], r["item"], r["mpn"] or "—", r["qty"], num(float(r["qty"]) * float(r["usd"]), 2), r["basis"]] for r in rows])
    out += ["", f"**Итого {num(total, 0)} USD** при бюджете 400, запас {num(400 - total, 0)}.", "",
            f"По источнику с ценой — {num(sure, 0)} USD, остальное — оценки без запроса продавцам. Самая неточная строка — токарная работа (80 USD за три детали): её запросить первой."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    for part in (torque, cutting, spindle, power, model):
        part()
    files = {"calculations.md": "# Расчёты\n\nПишет `check.py --write` из `params.py`, руками не править. Всё расчётное, измерений нет.\n\n" + "\n".join(doc), "cost.md": cost()}
    for name, text in files.items():
        f = HERE / "docs" / name
        text = text.rstrip() + "\n"
        if "--write" in sys.argv:
            f.write_text(text)
        elif not f.exists() or f.read_text() != text:
            bad.append(f"docs/{name} is stale: run check.py --write")
    print("\n".join(bad))
    sys.exit(1 if bad else 0)
