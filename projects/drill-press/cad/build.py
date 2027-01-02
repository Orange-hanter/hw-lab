"""Builds everything in this folder: python3 cad/build.py [--fast]   (needs the SolidCraft app, macOS)

press.sc           the model with its drawings inside, opened in SolidCraft
drawings/*.pdf     the same drawings for the workshop
img/               pictures
../build/print/    STL of the printed parts, each lying on its print face; ../build/step/ STEP of the turned ones
../build/cad.json  what the model measures: masses, clearances, travel (read by ../check.py)

--fast: model and checks only.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import press
from press import HERE, p
from sc import run

OUT = HERE.parent / "build"
# overlaps that are meant to be there
MEANT = [["Переходник:1", "Мотор-редуктор:1", "thread drawn at its minor diameter"], ["Датчик KTR-75:1", "Шток KTR-75:1", "rod inside the sensor"],
         *[["Корпус шпинделя:1", f"Шпилька M5×{q}", "tapped hole"] for q in ("175:1", "175:2", "262:1", "262:2")]]


def cmd(command, **params):
    return {"command": command, "params": params}


def model(out):
    run(press.build(), save=out)
    run(press.joints(press.SCREWS), src=out, save=out)


def sweep(occ, joint, end, step, against, clearance, bodies=None):
    kw = {"bodies": bodies} if bodies else {}
    return cmd("inspect.sweep_clearance", occurrence=f"{occ}:1" if ":" not in occ else occ, joint=joint, **{"from": 0, "to": end}, step=step, against=against, clearance=clearance, **kw)


ARM = ["Упор на колонну:1", "Стойка: основание с колонной:1"]
AROUND = ["Кольцо щитка:1", "Корпус шпинделя:1", "Стойка: каретка:1", "Патрон 13 мм:1", "Корпус муфты:1", "Крышка окна:1", "Микровыключатель KW12:1"]
TOUCH = [{"Рамка щитка", "Микровыключатель KW12"}]           # the plunger is not drawn, its stroke is checked by check.py


def checks(out):
    """Measures the model. Returns the numbers and a list of what is wrong. Several short runs side by side, about 20 s."""
    bad, near = [], {}
    steps = {
        "joints": [cmd("joint.list")],
        "up": [cmd("inspect.interference", exclude_pairs=MEANT)],
        "feed 1": [sweep(n, "Подача", p.STROKE, 15, ARM, 0.5) for n in ("Кожух мотора", "Полухомут редуктора:1", "Полухомут редуктора:2", "Корпус муфты")],
        "feed 2": [sweep(n, "Подача", p.STROKE, 15, ARM, 0.5) for n in ("Датчик KTR-75", "Скоба датчика:2", "Вентилятор 40 мм", "Кольцо щитка", "Щиток")],
        "guard 1": [sweep("Рамка щитка", "Щиток", 95, 9.5, AROUND, 0.5)],
        "guard 2": [sweep("Щиток", "Щиток", 95, 9.5, AROUND, 0.5)],
        "mass": [cmd("component.list", compact=True), cmd("component.properties", component="root")],
        "bodies": [cmd("inspect.check_body")],
    }
    with ThreadPoolExecutor(4) as pool:
        res = dict(zip(steps, pool.map(lambda q: run(q, src=out), steps.values())))
    j = res["joints"][0]
    if j.get("conflicts") or j.get("floating"):
        bad.append(f"joints: conflicts {j.get('conflicts')}, floating {j.get('floating')}")
    up = res["up"][0]
    bad += [f"overlap: {q['a']} | {q['b']} | {q['volume_mm3']:.1f} mm3 at {[round(v, 1) for v in q['center']]}" for q in up["interferences"] if q.get("intent", "unintended") == "unintended"]
    if up.get("unchecked") or up.get("truncated") or up.get("budget_exceeded"):
        bad.append("overlap check incomplete")
    for key in ("feed 1", "feed 2", "guard 1", "guard 2"):
        for r in res[key]:
            for q in r["pairs"]:
                pair = f"{q['a']} | {q['b']}"
                near[f"{key[:5].strip()}: {pair}"] = round(q["min_clearance"], 2)
                if q["unchecked_steps"]:
                    bad.append(f"{key}: {pair} not measured at every step")
                if q["first_contact"] is not None and {q["a"], q["b"]} not in TOUCH:
                    bad.append(f"{key}: {pair} closer than 0.5 mm from {q['first_contact']}: {q['min_clearance']:.2f} mm")
    if res["bodies"][0].get("verdict") != "sound":
        bad += [f"body {q.get('body')}: {q.get('kind')} {q.get('why')}" for q in res["bodies"][0].get("findings", []) if q.get("kind") in ("invalid", "crossing", "open_edge")]
    names = {c["id"]: c["name"] for c in res["mass"][0]["components"]}
    moving = {q.split(":")[0] if not q.startswith("Стойка") else q for q in press.HEAD + press.TURNING + press.GUARD}
    mass, com, total, count = {}, [0.0, 0.0, 0.0], 0.0, {}
    for b in res["mass"][1]["bodies"]:
        name, m = names.get(b["component"], "?"), b.get("mass_g") or 0
        mass[name] = mass.get(name, 0) + m
        count.setdefault(name, set()).add(b["name"])
        if name in moving:
            total += m
            com = [a + m * c for a, c in zip(com, b["center_of_mass"])]
    for name in press.ONE_BODY:
        if len(count.get(name, ())) != 1:
            bad.append(f"{name}: {len(count.get(name, ()))} bodies instead of one")
    return {"mass_g": {k: round(v, 1) for k, v in mass.items()}, "head_g": round(total), "head_com": [round(c / total, 1) for c in com], "clearance_mm": near}, bad


def main():
    sc, pdf, img = HERE / "press.sc", HERE / "drawings", HERE / "img"
    if (HERE / ".~press.sc.lock").exists() and "--force" not in sys.argv:
        print("press.sc is open in SolidCraft. Close it, or pass --force: unsaved changes there would collide with the new file")
        return 1
    for q in (pdf, img, OUT / "print", OUT / "step"):
        q.mkdir(parents=True, exist_ok=True)
    model(sc)
    numbers, bad = checks(sc)
    (OUT / "cad.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=1))
    print("\n".join(bad))
    if "--fast" not in sys.argv:
        import draw
        import export
        export.main(sc, OUT, img)
        for f in draw.main(sc, pdf / "DP-01-drill-press.pdf")["findings"]:
            if f["kind"] not in ("empty_field", "overridden", "not_ballooned"):
                print(f"drawing: {f['kind']} {f['object']['kind']} {f['why'][:160]}")
    sc.with_name(sc.name + ".bak").unlink(missing_ok=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
