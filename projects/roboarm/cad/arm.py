"""RoboArm RA-00 as a SolidCraft assembly: seven links with their servos and bearings, six joints, the gripper, a motion study.

Every part is modelled in the frame of its link (mech/dims.py). In q = 0 the arm is stretched along +X.
"""
import json
import sys
from math import degrees
from pathlib import Path

HERE = Path(__file__).resolve().parent
VOLUMES = HERE.parent / "mech/build/volumes.json"          # exact volumes from OpenCascade, left by mech/build.py
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "robodog/cad")]
import kernel  # noqa: E402
from sc import Script  # noqa: E402

B = kernel.load()
p = B.p
COLOR = {"link": "#e06c22", "base": "#59636e", "servo": "#33373c", "steel": "#d3d7db", "pad": "#26282b", "board": "#1f6b3a"}
RHO = {"PETG": 1.27, "TPU": 1.21}
# link: name, number; its parts: key in mech/build.py -> name, number, description
LINKS = {"base": ("Основание в сборе", "RA-01"), "turret": ("Турель в сборе", "RA-02"), "upper": ("Плечо в сборе", "RA-03"),
         "forearm": ("Предплечье в сборе", "RA-04"), "carrier": ("Поворотная часть в сборе", "RA-05"), "tool": ("Кисть в сборе", "RA-06"),
         "grip": ("Схват в сборе", "RA-07")}
PRINTED = {"base": ("Основание", "RA-01.01"), "tray": ("Лоток электроники", "RA-01.02"), "turret": ("Турель", "RA-02.01"), "upper_arm": ("Плечо", "RA-03.01"),
           "forearm": ("Предплечье", "RA-04.01"), "carrier": ("Водило кисти", "RA-05.01"), "tool": ("Кисть", "RA-06.01"), "palm": ("Ладонь", "RA-07.01"),
           "pinion": ("Шестерня m1 z20", "RA-07.02"), "jaw_l": ("Губка левая", "RA-07.03"), "jaw_r": ("Губка правая", "RA-07.04"),
           "pad_l": ("Накладка левая", "RA-07.05"), "pad_r": ("Накладка правая", "RA-07.05")}
SERVO_OF = {f"servo{i + 1}": j.servo for i, j in enumerate((*p.JOINTS, p.GRIPPER))}
BEARING = {"608": "608ZZ", "6804": "6804ZZ", "6809": "6809ZZ"}
AXES = ("z", "y", "y", "x", "y", "x")
OPEN = p.GRIP_MAX * 1000


def names():
    """(link, key) -> (component name, part number, description, bought, colour, material)."""
    out = {}
    for link, parts in B.links().items():
        of = LINKS[link][0].removesuffix(" в сборе").lower()
        for k in parts:
            if k in SERVO_OF:
                n = int(k[-1])
                what = f"сустав {n}" if n < 7 else "схват"
                out[link, k] = (f"Сервопривод {SERVO_OF[k]}, {what}", SERVO_OF[k], f"Сервопривод {SERVO_OF[k]}", True, "servo", SERVO_OF[k])
            elif k in BEARING:
                out[link, k] = (f"Подшипник {BEARING[k]}, {of}", BEARING[k], f"Подшипник {BEARING[k]}", True, "steel", BEARING[k])
            elif k == "pin":
                number = "RA-03.02" if link != "tool" else "RA-06.02"
                out[link, k] = (f"Ось опоры, {of}", number, "Ось опоры Ø8", False, "link", "PETG")
            elif k.startswith("touch"):
                side = "левый" if k.endswith("l") else "правый"
                out[link, k] = (f"Датчик пальца {side}", f"roboarm-touch-{'A1' if k.endswith('l') else 'B1'}", "Плата roboarm-touch", True, "board", "touch")
            elif k.startswith("magnet"):
                out[link, k] = (f"Магнит {'левый' if k.endswith('l') else 'правый'}", "NdFeB-D2x1", "Магнит NdFeB N35 Ø2×1, осевой", True, "steel", "magnet")
            elif k.startswith("horn"):
                out[link, k] = (f"Качалка MG90S, {'сустав 6' if k == 'horn6' else 'схват'}", "MG90S-horn", "Качалка из комплекта MG90S", True, "pad", "MG90S-horn")
            else:
                name, number = PRINTED[k]
                pad = k.startswith("pad")
                out[link, k] = (name, number, f"{name}, {'TPU 95A' if pad else 'PETG'}", False, "pad" if pad else "base" if link == "base" else "link",
                                "TPU" if pad else "PETG")
    return out


NAMES = names()


def shapes():
    """Link -> part shapes, the gripper open: the jaws have to be apart where the picture is taken."""
    out = B.links()
    return {**out, "grip": B.grip_at(out["grip"], OPEN)}


def flat(x, z):
    return [1, 0, 0, x, 0, 1, 0, 0, 0, 0, 1, z, 0, 0, 0, 1]


HOME = {"base": (0, 0), "turret": (0, B.L1), "upper": (0, B.L1), "forearm": (B.L2, B.L1), "carrier": (B.L2, B.L1), "tool": (B.L2 + B.L3, B.L1),
        "grip": (B.L2 + B.L3, B.L1)}


def build():
    s, all_shapes, made = Script(), shapes(), set()
    known = json.loads(VOLUMES.read_text()) if VOLUMES.exists() else {}
    for name, rho in RHO.items():
        s("material.create", name=name, density_g_cm3=rho)
    for link, parts in all_shapes.items():
        title, number = LINKS[link]
        s("component.create", name=title, parent="root", activate=True)
        s.meta(title, number, title)
        for key, shape in parts.items():
            name, number, desc, bought, color, material = NAMES[link, key]
            if material not in RHO and material not in made:            # substitute density: the mass of the bought part in the volume of the model
                grams = B.MASS[key] * 1000
                s("material.create", name=material, density_g_cm3=round(grams / (known.get(f"{link}/{key}") or kernel.volume(shape)) * 1000, 4))
                made.add(material)
            s.part(name, number, desc, material=None, purchased=bought, parent=title)
            kernel.emit(s, name, shape)
            metal = color == "steel"
            s("appearance.assign", bodies=[name], color=COLOR[color], opacity=1,
              pbr={"metallic": 0.85 if metal else 0.0, "roughness": 0.35 if metal else 0.6, "dielectric_ior": 1.5})
            s("material.assign", bodies=[name], material=material)
    s("component.activate", component="root")
    for link, (x, z) in HOME.items():
        s("occurrence.move", occurrence=f"{LINKS[link][0]}:1", to_matrix=flat(x, z), move_grounded=True)
    return s


JOINT = [f"θ{i + 1} {j.name}" for i, j in enumerate(p.JOINTS)]


def joints(components):
    s = Script()
    occ = {o["name"]: o["id"] for c in components for o in c["occurrences"]}
    order = list(LINKS)
    axis = {"z": ([0, 0, 1], [1, 0, 0]), "y": ([0, -1, 0], [1, 0, 0]), "x": ([1, 0, 0], [0, 1, 0])}          # right hand about it = the sign of the firmware
    for i, j in enumerate(p.JOINTS):
        x, z = HOME[order[i + 1]]
        zd, xd = axis[AXES[i]]
        a, b = ({"occurrence": occ[f"{LINKS[order[k]][0]}:1"], "point": [x, 0, z], "z": zd, "x": xd} for k in (i, i + 1))
        s("joint.create", type="revolute", name=JOINT[i], a=a, b=b, flip=True, quiet=True, limits=[[round(degrees(j.lo), 3), round(degrees(j.hi), 3)]])
    steps = [(0, 0, 0, 0, 0, 0), (-22, 64, -69, 0, -85, 0), (-22, 50, -84, 0, -56, 0), (-22, 64, -69, 0, -85, 0), (45, 58, -60, 0, -88, 0),
             (45, 42, -80, 0, -52, 0), (45, 58, -60, 0, -88, 0), (0, 0, 0, 0, 0, 0)]                          # pick and place of sim/run.py, rounded
    s("motion.study", name=STUDY, steps=12 * (len(steps) - 1),
      keys=[{"joint": n, "points": [[12 * k, q[i]] for k, q in enumerate(steps)], "easings": ["ease_in_out"] * (len(steps) - 1)} for i, n in enumerate(JOINT)])
    return s


STUDY = "Взять и переставить"
