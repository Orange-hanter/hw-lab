#!/usr/bin/env python3
"""params.py -> components/arm_core/model/robot_model.hpp (generated, committed so that the firmware builds without python).

    gen_params.py               write the header
    gen_params.py --check       exit 1 if it is stale
    gen_params.py --course F    write the header of the teaching model (course/assets/robot.json) to F, for test/ only
"""
import json
import sys
from math import radians
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import params as p  # noqa: E402


def lit(v):
    t = f"{float(v):.7g}"
    return (t if any(c in t for c in ".e") else t + ".0") + "f"


def render(source, links, levers, payload, joints, grip, zones, points):
    """joints: name, servo name, channel, min, max, stall torque, current limit; zones: base radius and height, lowest wrist."""
    channels = [j[2] for j in joints] + [grip[0]]
    assert len(joints) == 6 and len(set(channels)) == 7 and all(0 <= c < 16 for c in channels), "PCA9685 channels must differ, 0..15"
    out = [f"// Создано firmware/gen_params.py из {source}. Не править вручную.", "#pragma once", "#include <cstdint>", "", "namespace robot {",
           "// Метры, килограммы, радианы, Н·м, амперы."]
    const = lambda k, v: out.append(f"inline constexpr float {k} = {lit(v)};")  # noqa: E731
    for i, v in enumerate(links, 1):
        const(f"L{i}", v)
    out.append("// Сумма m·x всего, что висит за плечом, локтем и кистью, без груза, кг·м.")
    for k, v in zip("ABC", levers):
        const(f"LEVER_{k}", v)
    const("PAYLOAD_MAX", payload)
    const("GRIP_WIDTH", grip[1])
    out += ["", "struct Joint {", "  uint8_t channel;", "  float min, max;", "  float stallTorque;", "  float currentLimit;  // дольше этого тока держать нельзя", "};",
            "inline constexpr Joint JOINTS[6] = {"]
    out += [f"    {{{c}, {lit(lo)}, {lit(hi)}, {lit(t)}, {lit(i)}}},  // θ{n} {name}, {servo}" for n, (name, servo, c, lo, hi, t, i) in enumerate(joints, 1)]
    out += ["};", f"inline constexpr uint8_t GRIPPER_CHANNEL = {grip[0]};"]
    const("GRIPPER_CURRENT_LIMIT", grip[2])
    const("GRIPPER_TOUCH_CURRENT", grip[3])
    out += ["// Секунды тока выше предела: до остановки и до снятия момента, обе от начала перегрузки."]
    const("OVERLOAD_STOP", p.OVERLOAD_STOP)
    const("OVERLOAD_OFF", p.OVERLOAD_OFF)
    out += ["", "// Сенсорные пальцы: x = TRAVEL·(1 − ∛(B0/B)), сила = STIFF·(x + CUBIC·x³), сдвиг = SHEAR·(Bx/B − в покое); mech/touch.py."]
    for k in ("TOUCH_TRAVEL", "TOUCH_STIFF", "TOUCH_CUBIC", "TOUCH_SHEAR", "TOUCH_CROSS", "TOUCH_CROSS_D", "TOUCH_ON", "MU_PAD", "GRIP_FORCE", "GRIP_FORCE_MAX"):
        const(k, getattr(p, k))
    out += ["", "// Запретные зоны: цилиндр базы, стол."]
    for k, v in zip(("BASE_RADIUS", "BASE_HEIGHT", "WRIST_LOW"), zones):
        const(k, v)
    out += ["struct ToolPoint { float x, y, z, table; };  // от центра кисти; table — наименьшая высота над столом",
            f"inline constexpr ToolPoint TOOL_POINTS[{len(points)}] = {{"]
    out += ["    {" + ", ".join(map(lit, q)) + "}," for q in points]
    return "\n".join([*out, "};", "}  // namespace robot", ""])


def real():
    limit = lambda s: p.current(s, p.HOLD_SHORT * s.stall)  # noqa: E731
    gs = p.SERVOS[p.GRIPPER.servo]
    joints = [(j.name, j.servo, j.channel, j.lo, j.hi, p.SERVOS[j.servo].stall, limit(p.SERVOS[j.servo])) for j in p.JOINTS]
    return render("params.py", (p.L1, p.L2, p.L3, p.L4), (p.LEVER_A, p.LEVER_B, p.LEVER_C), p.PAYLOAD_MAX, joints,
                  (p.GRIPPER.channel, p.GRIP_MAX, limit(gs), p.current(gs, p.HOLD_CONT * gs.stall)), (*p.BASE_ZONE, p.WRIST_LOW), p.TOOL_POINTS)


def course():
    r = json.loads((HERE.parent / "course/assets/robot.json").read_text(encoding="utf-8"))
    l1, l2, l3, l4 = (v / 1000 for v in r["linksMm"].values())
    m = r["massesKg"]
    a = m["upperArm"] * l2 / 2 + (m["forearm"] + m["forearmRoll"] + m["wrist"] + m["gripper"]) * l2
    b = m["forearm"] * l3 / 2 + m["forearmRoll"] * r["forearmRollOffsetMm"] / 1000 + (m["wrist"] + m["gripper"]) * l3
    c = m["wrist"] * l4 / 2 + m["gripper"] * l4
    torque = lambda s: r["servos"][s]["stallTorqueKgCm"] * p.KGCM * min(1, r["supplyVoltage"] / r["servos"][s]["ratedVoltage"])  # noqa: E731
    joints = [(j["name"], j["servo"], j["channel"], *map(radians, j["limitsDeg"]), torque(j["servo"]), 99) for j in r["joints"]]
    return render("course/assets/robot.json", (l1, l2, l3, l4), (a, b, c), m["payloadMax"], joints, (r["gripper"]["channel"], 0.025, 99, 99),
                  (0.085, 0.125, 0.035), [(l4, 0, 0, 0.020)])


if __name__ == "__main__":
    if "--course" in sys.argv:
        out, text = Path(sys.argv[sys.argv.index("--course") + 1]), course()
    else:
        out, text = HERE / "components/arm_core/model/robot_model.hpp", real()
    if "--check" in sys.argv:
        sys.exit(0 if out.exists() and out.read_text(encoding="utf-8") == text else f"{out} is stale: run gen_params.py")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
