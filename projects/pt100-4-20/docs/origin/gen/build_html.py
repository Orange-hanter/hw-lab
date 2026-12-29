#!/usr/bin/env python3
"""Assemble the self-contained HTML report: 3 sheets + tables + BOM."""
import json, os, sys, csv
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit, sheet1, sheet2, sheet3

OUT = os.path.join(HERE, "..", "out")
C = json.load(open(os.path.join(OUT, "calc.json")))
D = C["digital"]; D2 = C["digital2"]

CSS = """
:root{color-scheme:light dark;--bg:#ffffff;--fg:#15181c;--muted:#5b6470;--accent:#0b5cad;
 --border:#d5dbe2;--card:#ffffff;--code:#f3f5f8;
 --foreground:#15181c;--muted-foreground:#5b6470}
@media (prefers-color-scheme:dark){:root{--bg:#0e1116;--fg:#e6eaf0;--muted:#98a3b2;
 --accent:#6fb3ff;--border:#2a323d;--card:#131920;--code:#1a2029;
 --foreground:#e6eaf0;--muted-foreground:#98a3b2}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
 font:15px/1.5 -apple-system,BlinkMacSystemFont,"Helvetica Neue",Arial,sans-serif;
 padding:22px 28px 70px;max-width:1520px}
h1{font-size:27px;margin:0 0 4px}
h2{font-size:21px;margin:34px 0 8px;border-bottom:1px solid var(--border);padding-bottom:4px}
h3{font-size:16.5px;margin:20px 0 4px}
p{margin:6px 0}
.sub{color:var(--muted);font-size:14px}
table{border-collapse:collapse;width:100%;font-size:13.5px;margin:8px 0 16px}
th,td{border:1px solid var(--border);padding:4px 8px;text-align:left;vertical-align:top}
th{background:var(--code);font-weight:600}
td.n,th.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.fig{margin:6px 0 18px;overflow:auto;border:1px solid var(--border);border-radius:6px;background:var(--card)}
.fig svg{width:100%;height:auto;min-width:1050px;display:block}
.note{color:var(--muted);font-size:13px}
.tag{display:inline-block;border:1px solid var(--border);border-radius:4px;padding:1px 6px;font-size:12.5px;margin-right:6px;background:var(--code)}
code{background:var(--code);padding:1px 4px;border-radius:3px;font-size:13px}
ul{margin:6px 0 6px 18px;padding:0}
li{margin:2px 0}
.two{display:grid;grid-template-columns:1fr 1fr;gap:0 26px}
@media (max-width:900px){.two{grid-template-columns:1fr}}
"""


def tbl(head, rows, numcols=()):
    h = "".join(f'<th class="{"n" if i in numcols else ""}">{c}</th>' for i, c in enumerate(head))
    body = ""
    for r in rows:
        tds = "".join(f'<td class="{"n" if i in numcols else ""}">{c}</td>' for i, c in enumerate(r))
        body += f"<tr>{tds}</tr>"
    return f"<table><thead><tr>{h}</tr></thead><tbody>{body}</tbody></table>"


def n(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ")


# ---------------- tables ----------------
spec = tbl(["Параметр", "Значение", "Примечание"], [
    ["Вход", "Pt100, IEC 60751 (α = 3850 ppm/K)", "3-пров. подключение (2-пров. — см. ниже)"],
    ["Диапазон (принят по умолчанию)", "−50…+150 °C", "пересчёт под другой диапазон — таблица ниже"],
    ["Выход", "4–20 мА, 2-проводный токовый конвертер", "питание из петли, 7.5…36 В"],
    ["Питание петли", "24 В ±10 %, R_L = 250 Ω → V_O = 1…5 В", "V_PS,min = 13.9 В"],
    ["Передача", "I_O = 4 + 16·(T + 50)/200 мА", "R² при 2-точечной линеаризации"],
    ["Точность (расчёт)", "±1.74 % без подстройки; ±0.01 % + дрейф после 2-точечной подстройки", "макс. по datasheet; дрейф 0.37 % на 20 K"],
    ["Самонагрев RTD", "0.8 мА → 0.10 мВт при 150 °C", "< 0.05 °C в защитной гильзе (оценка)"],
    ["Диагностика", "обрыв → 2.2 / 27 мА; КЗ → 4 мА", "вне диапазона 4…20 мА"],
], numcols=())

arch = tbl(["Критерий", "A: XTR105 (аналог, листы 1–2)", "B: ADS124S08 + STM32G071 + XTR116 (лист 3)"], [
    ["Разрешение", "шум 30 нА п-п ≈ 0.001 °C; предел — не разрядность", "24 бит: 1 LSB = 0.00002 °C"],
    ["Диапазон", "задан резисторами RZ, RG, RLIN", "любой, в прошивке"],
    ["Линеаризация", "аппаратная (VLIN, RLIN1/2), остаток 0.017 °C", "полином IEC 60751 в МК, ±0.01 °C"],
    ["Без калибровки", "±1.74 % FS (макс.)", "±0.3 %"],
    ["После 2-точечной подстройки", "±0.01 % + дрейф 0.37 % / 20 K", "±0.1 % + дрейф ≈0.3–0.6 % / 125 K"],
    ["Дрейф за 125 K (тип.)", "0.71 %", "0.3–0.6 %"],
    ["Проводность RTD", "3 пров. (2 пров. с линеаризацией — отдельные RG)", "3 или 4 пров."],
    ["Диагностика", "ток 2.2 / 27 / 4 мА (вне шкалы)", "флаг обрыва/КЗ + аварийный ток по NAMUR"],
    ["Прошивка", "нет", "~200 строк + калибровка в EEPROM"],
    ["Потребление", "— (весь ток петли)", "1.79 мА (порог 3.5 мА)"],
    ["Цена ИС (ориентир, qty 1)", "XTR105 ≈ $3–5", "ADS124S08 ≈ $8–12, G071 ≈ $1.5, XTR116 ≈ $3–5"],
    ["Когда брать", "просто, надёжно, без ПО, 1 датчик = 1 диапазон", "нужны смена диапазона, 4 пров., диагностика, HART"],
])

vals = tbl(["Величина", "Формула", "Расчёт", "Принято (ряд E96)"], [
    ["R_Z = R(−50 °C)", "R_Z = R(T_min)", f"{C['R']['RZ']:.3f} Ω", "78.7 Ω 0.1 % + TR1 10 Ω"],
    ["R1 = R(+50 °C)", "R1 = R(T_mid)", f"{C['R']['R1']:.3f} Ω", "—"],
    ["R2 = R(+150 °C)", "R2 = R(T_max)", f"{C['R']['R2']:.3f} Ω", "—"],
    ["Δ", "2R1 − R2 − R_Z", f"{C['R']['DELTA']:.3f} Ω", "кривизна Pt100 (×2)"],
    ["V_FS", "0.8 мА · (R2 − R_Z)", f"{C['R']['VFS_mV']:.2f} мВ", "—"],
    ["R_G (3 пров.)", "2(R2−RZ)(R1−RZ)/(R2−R1)", f"{C['R_good']['RG_3W']:.2f} Ω", "158 Ω 0.1 % + TR2 10 Ω"],
    ["R_LIN1", "1000·(R2−R1)/(2Δ)", f"{C['R_good']['RLIN1']:.0f} Ω", f"{C['std']['RLIN1']/1000:.1f} кΩ 1 %"],
    ["R_LIN2", "(1000+R_G)(R2−R1)/(2Δ)", f"{C['R_good']['RLIN2']:.0f} Ω", f"{C['std']['RLIN2']/1000:.1f} кΩ 1 %"],
    ["R_G (2 пров., с лин.)", "[2R1(R2+RZ)−4R2RZ]/(R2−R1)", f"{C['R_2w']['RG_2W']:.2f} Ω", "альтернатива для 2-проводного RTD"],
    ["R_G без линеаризации", "2500 · V_FS", f"{C['RG_NOLIN']:.2f} Ω", "ошибка ±0.75 % FS"],
])

sp = []
for s in C["spans"]:
    sp.append([f"{s['Tlo']:+.0f}…{s['Thi']:+.0f} °C", f"{s['RZ']:.3f} Ω", f"{s['RG']:.1f} Ω", f"{s['RG_std']:.1f}".rstrip("0").rstrip("."),
               f"{s['RLIN1']/1000:.2f} кΩ", f"{s['RLIN1_std']/1000:.1f} кΩ", f"{s['RLIN2']/1000:.2f} кΩ",
               f"{s['RLIN2_std']/1000:.1f} кΩ"])
spans_tbl = tbl(["Диапазон", "R_Z", "R_G", "E96", "R_LIN1", "E96", "R_LIN2", "E96"], sp, numcols=(1, 2, 3, 4, 5, 6, 7))

chk = []
for c in C["check"]:
    chk.append([f"{c['T']:+.0f}", f"{c['R']:.3f}", f"{c['I_mA']:.4f}", f"{c['I_ideal_mA']:.4f}",
                f"{(c['I_mA'] - c['I_ideal_mA']) * 1e3 * (200 / 16):+.3f}"])
chk_tbl = tbl(["T, °C", "R(T), Ω", "I_O расч., мА", "идеал, мА", "откл., °C"], chk, numcols=(0, 1, 2, 3, 4))

bud = []
for b in C["budget"]:
    bud.append([b["name"], n(b["unadj"]), n(b["adj"]), n(b["drift20"]), n(b["drift125"])])
bud.append(["<b>ИТОГО, ppm FS</b>", f"<b>{n(C['b_unadj'])}</b>", f"<b>{n(C['b_adj'])}</b>",
            f"<b>{n(C['b_d20'])}</b>", f"<b>{n(C['b_d125'])}</b>"])
bud.append(["<b>% от диапазона 16 мА</b>", f"<b>{C['b_unadj']/1e4:.2f} %</b>", f"<b>{C['b_adj']/1e4:.3f} %</b>",
            f"<b>{C['b_d20']/1e4:.2f} %</b>", f"<b>{C['b_d125']/1e4:.2f} %</b>"])
bud_tbl = tbl(["Источник ошибки (max по даташиту)", "Нач., не подстр.", "Нач., после TR1/TR2",
               "Дрейф 20 K", "Дрейф 125 K"], bud, numcols=(1, 2, 3, 4))

cp = []
for c in C["comp"]:
    cp.append([f"{c['RL']:.0f} Ω", f"{c['Vmin']:.1f} В", f"{c['Rcable']:.0f} Ω", f"{c['km']:.1f} км",
               f"{c['Pq1_24']*1e3:.0f} мВт", f"{c['Pq1_36']*1e3:.0f} мВт"])
cp_tbl = tbl(["R_L", "V_PS,min (с мостом)", "макс. R кабеля при 24 В", "длина кабеля 0.5 мм²",
              "P(Q1) при 24 В", "P(Q1) при 36 В"], cp, numcols=(0, 1, 2, 3, 4, 5))

bom1 = tbl(["Поз.", "Номинал / тип", "Корпус", "Кол.", "Назначение"], [
    ["U1", "XTR105UA", "SOIC-14", "1", "4–20 мА, 2×800 мкА, линеаризация"],
    ["Q1", "FCX690BTA (или 2N4922G)", "SOT-89 / TO-126", "1", "внешний транзистор петли, ≤ 0.53 Вт"],
    ["RZ", "78.7 Ω, 0.1 %, 25 ppm/K", "0603/0805", "1", "R_Z (ноль)"],
    ["TR1", "10 Ω, 25 оборотов (3296W)", "3296W", "1", "подстройка нуля"],
    ["RG", "158 Ω, 0.1 %, 25 ppm/K", "0603/0805", "1", "R_G (полоса)"],
    ["TR2", "10 Ω, 25 оборотов", "3296W", "1", "подстройка полосы"],
    ["RLIN1", "16.2 кΩ, 1 %", "0603", "1", "R_LIN1"],
    ["RLIN2", "18.7 кΩ, 1 %", "0603", "1", "R_LIN2"],
    ["RCM", "1 кΩ, 1 %", "0603", "1", "возврат токов на IRET"],
    ["C1, C4", "10 нФ, 50 В, X7R", "0805", "2", "C1 у выв. 10/7; C4 у входа"],
    ["C2", "10 нФ, 50 В", "0805", "1", "опц., на клеммах J1"],
    ["D1…D4", "MB6S (мост 0.5 А / 600 В)", "SOP-4", "1", "защита от обратной полярности, −1.4 В"],
    ["D5", "SMBJ33CA (при V_PS ≤ 26 В)", "SMB", "1", "TVS на клеммах J1"],
    ["Q2", "MMBT2222 (опц.)", "SOT-23", "1", "обрыв RTD → 2.2 / 27 мА"],
], numcols=(3,))

bom2 = tbl(["Поз.", "Номинал / тип", "Кол.", "Назначение"], [
    ["U2", "ADS124S08 (или ADS124S06, 6 каналов)", "1", "24-бит ΔΣ, 2 IDAC, PGA, SPI"],
    ["U3", "STM32G071K8 (12-бит ЦАП, 2 канала)", "1", "линеаризация, калибровка, SPI slave"],
    ["U5", "XTR116UA", "1", "I_O = 100·I_IN, VREG 5 В"],
    ["U4", "LDO 3.3 В (XC6206P332 / TLV70433)", "1", "питание МК и DVDD АЦП"],
    ["Q1", "FCX690B", "1", "внешний транзистор петли"],
    ["RREF", "6.65 кΩ, 0.1 %, 25 ppm/K", "1", "VREF = 250 мкА × 6.65 кΩ = 1.66 В"],
    ["R_IN", "16.5 кΩ, 0.1 %, 25 ppm/K", "1", "ЦАП 0.66…3.3 В → 40…200 мкА"],
    ["R, C входа", "1 кΩ + 100 нФ (2 канала)", "—", "ФНЧ/защита входов AINx"],
    ["защита, развязка", "мост MB6S, TVS, 100 нФ × 6, 1 мкФ × 2", "—", "как на листе 1"],
], numcols=(2,))

html = f"""<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Pt100 → 4–20 мА: устройство и расчёт</title><style>{CSS}</style></head><body>

<h1>Pt100 → 4–20 мА: двухпроводный преобразователь</h1>
<p class="sub">Проект: аналоговый вариант на XTR105 (листы 1–2) + цифровой вариант на ADS124S08 / STM32G071 / XTR116 (лист 3).
Диапазон по умолчанию −50…+150 °C, петля 24 В, R_L = 250 Ω. Все числа получены в <code>gen/calc.py</code> → <code>out/calc.json</code>.</p>

<h2>1 · Что спроектировано</h2>
{spec}
<p class="note">Допущения: 3-проводный Pt100 в гильзе; 24 В ±10 % (допустимо 7.5…36 В); приёмник — АИ ПЛК 250 Ω (1…5 В);
температура платы −40…+85 °C. Диапазон задан резисторами; таблица пересчёта на другие диапазоны — §6.</p>

<h2>2 · Выбор архитектуры</h2>
{arch}
<p><b>Рекомендация:</b> для одного фиксированного диапазона и без прошивки — вариант A (XTR105): 9 деталей, нет ПО, ошибка после
2-точечной подстройки ±0.01 % + дрейф. Вариант B — когда нужны смена диапазона, 4-проводное подключение, флаговая диагностика
или HART: точность после калибровки ±0.1 %, дрейф того же порядка (его задают TCR RREF и XTR116, а не разрядность АЦП).</p>

<h2>3 · Лист 1 — петля, выходной каскад, защита</h2>
<div class="fig">{sheet1.build(kit.VAR)}</div>
<p class="note">Q1 проводит основную часть тока и рассеивает до 0.53 Вт при 36 В — поэтому вынесен из корпуса ИС.
C1 ставится вплотную к выводам 10 и 7. Ключевая формула: I_O = 4 мА + 40·V_IN/R_G, V_IN = V(13) − V(2).</p>

<h2>4 · Лист 2 — сеть датчика: 3-проводный Pt100 и линеаризация</h2>
<div class="fig">{sheet2.build(kit.VAR)}</div>
<p class="note">Два согласованных источника 800 мкА питают RTD (выв. 1) и R_Z (выв. 14). Узел VLIN через R_LIN1 и R_LIN2
вводит малую положительную обратную связь: это квадратичная поправка, обратная кривизне Pt100 (−5.775e-7·T²).</p>

<h2>5 · Расчёт: номиналы и передаточная функция</h2>
{vals}
<p class="note">Формулы — из SBOS061D (Fig. 7-1 примечания 2–3; Table 7-1). Проверка: подстановка примера TI (−100…+200 °C)
даёт R_G = 242.2 Ω (TI 242.3), R_LIN1 = 10.52 кΩ (TI 10.5 к), R_LIN2 = 13.07 кΩ (TI 13 к). Собственный вывод из Fig. 6-1
(V_LIN = V_IN+ + (1 кΩ/R_G)·V_IN) даёт те же три формулы.</p>

<h3>Остаточная ошибка</h3>
<ul>
<li>После округления R_LIN1/R_LIN2 до E96 (R_Z, R_G подстроены точно): <b>±{C['err_after_round_ppm']/1e4:.3f} % FS = ±{C['errC_round']:.3f} °C</b>.</li>
<li>Идеальные номиналы: ±{C['err_lin_ppm']/1e4:.3f} % FS (остаток кубического члена Pt100).</li>
<li>Без линеаризации (R_G = 2500·V_FS): ±{abs(C['err_nolin_ppm'])/1e4:.2f} % FS ≈ {abs(C['err_nolin_ppm'])/1e4*200:.1f} °C на середине диапазона.</li>
<li>Без подстройки (R_G 158 Ω, R_Z 80.6 Ω, R_LIN E96): {C['err_notrim_ppm']/1e4:+.2f} % FS.</li>
</ul>

<h3>Контрольная таблица: ток по температуре (после подстройки R_Z и R_G)</h3>
{chk_tbl}

<h2>6 · Пересчёт на другие диапазоны</h2>
<p class="note">Формулы те же; R_LIN — ближайшие 1 %, R_G и R_Z — с подстроечником. Для 2-проводного RTD брать R_G из строки
«2 пров.» §5 и учитывать сопротивление жил (0.1 Ω кабеля ≈ 0.26 °C).</p>
{spans_tbl}

<h2>7 · Бюджет ошибок (ppm от 16 мА = 200 K)</h2>
{bud_tbl}
<p class="note">«Нач.» — начальные ошибки (max по SBOS061D, вариант XTR105P/U). TR1/TR2 снимают V_OS, смещение нуля, ошибку
тока возбуждения, рассогласование источников и начальную крутизну; остаются нелинейность + дрейф. Дрейф: 20 K — типичное
колебание температуры внутри шкафа; 125 K — весь диапазон −40…+85 °C. Типичный (не max) дрейф за 125 K:
{C['typ125']/1e4:.2f} % (включая TCR резисторов 25 ppm/K).</p>

<h2>8 · Питание петли и нагрузка</h2>
{cp_tbl}
<p class="note">V_PS,min = 7.5 В (V+ относительно IO) + 1.4 В (мост) + 0.02 А·R_L. Длина кабеля — при 24 В и медном кабеле
0.5 мм² (36 Ω/км на жилу, 72 Ω/км в шлейфе). P(Q1) = (V_PS − 0.02·R_L − 7.5 В)·0.02 А. Самонагрев RTD: 0.8² мА²·157.3 Ω = {C['P_rtd_uW']:.1f} мкВт.</p>

<h2>9 · Настройка (2 точки)</h2>
<ul>
<li>Стенд: 24 В, R_L = 250 Ω 0.1 %, мультиметр 4.5 разряда на R_L (1.000…5.000 В ↔ 4…20 мА), магазин сопротивлений (4-проводное включение) вместо RTD.</li>
<li>Подать R_Z = 80.306 Ω → TR1 → 4.000 мА (±0.01 мА).</li>
<li>Подать R2 = 157.325 Ω → TR2 → 20.000 мА.</li>
<li>Повторить 2–3 раза (нуль ↔ полоса слегка связаны).</li>
<li>Контроль: R1 = 119.397 Ω → 12.000 мА ±0.1 %; 0 °C (100.000 Ω) → {C["check"][2]["I_mA"]:.4f} мА.</li>
<li>Записать паспорт: I(4 мА) при R_Z, I(20 мА) при R2, остаточная нелинейность.</li>
</ul>

<h2>10 · Лист 3 — цифровой вариант (блок-схема)</h2>
<div class="fig">{sheet3.build(kit.VAR)}</div>
<p class="note">IDAC 250 мкА на канал (2 канала → 0.5 мА), RREF 6.65 кΩ → VREF = 1.66 В; PGA ×64, диф. размах {D2['v_in_fs_adc']:.2f} В при 19.3 мВ на входе (74 % шкалы).
ЦАП 12 бит: шаг {D2['dac_step_mV']:.3f} мВ = {D2['dac_step_uA']:.2f} мкА = {D2['dac_step_C']:.3f} °C. R_IN = 16.5 кΩ:
{D2['V_DAC_LO']}…{D2['V_DAC_FS']} В ↔ {D2['I_IN_LO_mA']*1e3:.0f}…{D2['I_IN_FS_mA']*1e3:.0f} мкА ↔ 4…20 мА.
Ратиометрия (IDAC питает RTD и RREF) убирает дрейф IDAC; остаётся TCR RREF и XTR116. Суммарный ток потребления {D['Iq_loop_ma']:.2f} мА (включая 2×IDAC 0.5 мА и R_IN 0.2 мА), запас до 4 мА ≈ 2.2 мА.</p>

<h2>11 · Спецификация (BOM)</h2>
<h3>Вариант A (аналог, листы 1–2)</h3>
{bom1}
<h3>Вариант B (цифровой, лист 3)</h3>
{bom2}
<p class="note">Цены не проверялись — ориентир по каталогам на дату проектирования.</p>

<h2>12 · Что проверено и что — нет</h2>
<div class="two">
<div>
<h3>Проверено расчётом</h3>
<ul>
<li>Уравнения R_G/R_LIN из даташита совпадают с выводом из внутренней схемы XTR105 (Fig. 6-1) и с примером TI −100…+200 °C.</li>
<li>Модель 3-проводной схемы (V_LIN, I_LIN1 = I_LIN2, падение на жилах) даёт 4.000 / 12.000 / 20.000 мА в трёх точках.</li>
<li>Остаток после округления E96: ±{C['errC_round']:.3f} °C; без линеаризации ±{abs(C['err_nolin_ppm'])/1e4*200:.1f} °C.</li>
<li>Бюджет ошибок — по max-значениям SBOS061D; петля, R_L, длина кабеля, P(Q1).</li>
<li>Цифровой вариант: размах АЦП, шаг ЦАП, ток потребления.</li>
</ul>
</div>
<div>
<h3>Не проверено</h3>
<ul>
<li>Стенд, макет, реальные измерения — расчёт только.</li>
<li>Точные цены и наличие; альтернативы (AD5421 и др.) не сверялись по даташиту.</li>
<li>Тепловой расчёт Q1 на конкретной плате (θ_JA корпуса), длина/сечение кабеля — по месту.</li>
<li>Взрывозащита (Ex i) не рассматривалась: нужны барьеры и искробезопасные номиналы.</li>
</ul>
</div>
</div>

<h2>13 · Ограничения варианта A</h2>
<ul>
<li>2-проводный RTD: сопротивление жил входит в измерение (1 Ω ≈ 2.6 °C). Для удалённого датчика — только 3 провода (листы 1–2).</li>
<li>Диапазон задаётся резисторами; перенастройка — пайкой R_Z, R_G, R_LIN.</li>
<li>Погрешность после подстройки упирается в дрейф (0.37 % на 20 K макс.) — калибровать при рабочей температуре или ставить в шкаф.</li>
<li>Обрыв RTD даёт ток вне 4…20 мА — приёмник должен иметь уставку «обрыв». На 4 мА (КЗ) не отличить от T_min: нужна проверка тока 0 (нет петли) на стороне ПЛК.</li>
</ul>

<p class="sub" style="margin-top:28px">Файлы: <code>gen/calc.py</code> — расчёт; <code>gen/sheet1.py</code>, <code>sheet2.py</code>, <code>sheet3.py</code> — чертежи; <code>gen/kit.py</code> — символы;
<code>gen/build_html.py</code> — эта страница; <code>out/calc.json</code>, <code>out/bom.csv</code>, <code>out/sheet*.svg</code>.</p>
</body></html>"""

open(os.path.join(OUT, "schematic.html"), "w").write(html)
print("wrote schematic.html", len(html))

# bom.csv
with open(os.path.join(OUT, "bom.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["variant", "pos", "value", "package", "qty", "note"])
    for pos, val, pkg, q, note in [
        ("U1", "XTR105UA", "SOIC-14", 1, "4-20mA transmitter"), ("Q1", "FCX690BTA", "SOT-89", 1, "pass transistor"),
        ("RZ", "78.7R 0.1% 25ppm", "0603", 1, "RZ"), ("TR1", "10R 25-turn", "3296W", 1, "zero trim"),
        ("RG", "158R 0.1% 25ppm", "0603", 1, "RG"), ("TR2", "10R 25-turn", "3296W", 1, "span trim"),
        ("RLIN1", "16.2k 1%", "0603", 1, "RLIN1"), ("RLIN2", "18.7k 1%", "0603", 1, "RLIN2"),
        ("RCM", "1k 1%", "0603", 1, "RCM"), ("C1,C4", "10nF 50V X7R", "0805", 2, "bypass"),
        ("C2", "10nF 50V", "0805", 1, "optional"), ("D1-D4", "MB6S", "SOP-4", 1, "bridge"),
        ("D5", "SMBJ33CA", "SMB", 1, "TVS"), ("Q2", "MMBT2222", "SOT-23", 1, "optional open-RTD")]:
        w.writerow(["A", pos, val, pkg, q, note])
    for pos, val, q, note in [
        ("U2", "ADS124S08", 1, "24-bit ADC"), ("U3", "STM32G071K8", 1, "MCU"), ("U5", "XTR116UA", 1, "loop tx"),
        ("U4", "LDO 3.3V", 1, "power"), ("Q1", "FCX690B", 1, "pass"), ("RREF", "6.65k 0.1%", 1, "ref"),
        ("R_IN", "16.5k 0.1%", 1, "V->I")]:
        w.writerow(["B", pos, val, "-", q, note])
print("wrote bom.csv")
