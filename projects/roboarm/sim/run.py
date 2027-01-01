# /// script
# requires-python = ">=3.11"
# dependencies = ["mujoco>=3.2", "numpy", "pillow"]
# ///
"""Drive the arm in MuJoCo with the real firmware/components/arm_core and report torques, currents and errors.

    uv run sim/run.py                 all scenarios, load table, exit 1 if one fails
    uv run sim/run.py --only pick     scenarios with this word in the name
    uv run sim/run.py --worst         the same with weaker, softer and loose servos, one at a time and together; exit 0
    uv run sim/run.py --shot out.png  contact sheet of the pick and place (needs a GL backend)

Modelled: text commands, 50 Hz pulses, servo as a DC motor with a proportional controller (full duty at params.FULL_ERR,
torque falls with speed), gear friction of 2 %, supply current per servo fed back to the overload protection,
soft islands of the pads with their magnets: fields by mech/touch.py with noise, offset and the earth field.
Gear play only with --worst: the link swings freely between the gear teeth and the servo does not see it, which is the bad case.
Not modelled: link flex, heating, supply droop.
"""
import argparse
import ctypes as C
import itertools
import math
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402
from model import p  # noqa: E402

CORE = HERE.parent / "firmware/components/arm_core"
STATES = ("NO_DRIVER", "FAULT", "DISABLED", "ENABLING", "IDLE", "MOVING", "STOPPED")
F6, F7 = C.c_float * 6, C.c_float * 7
REST, OFFSET = 17.8, np.array([[0.6, -0.4, 0.3], [-0.5, 0.3, -0.5]])        # mT: field at rest, offsets of the chips and of crooked magnets
NOISE, EARTH = np.array([0.022, 0.022, 0.011]), np.array([0.02, 0.0, -0.045])
SERVO = [p.SERVOS[j.servo] for j in (*p.JOINTS, p.GRIPPER)]
STALL, SPEED, I_STALL, I_IDLE = (np.array([getattr(s, k) for s in SERVO]) for k in ("stall", "speed", "i_stall", "i_idle"))
US_PER_RAD = 2000 / math.pi
PINION = 0.010                                   # m, mech/dims.py: G_M * G_Z / 2
GRIP_US = (1200, 1200 + p.GRIP_MAX / 2 / PINION * US_PER_RAD)          # what the builder finds with PULSE 7
DT = 1 / p.CTRL_HZ
MESH = math.radians(0.2)                         # gear teeth give this much at the stall torque, assumption; only with play
DEAD, STICK, PAD_OFF = math.radians(0.45), 1.0, 1.15             # gripper servo: dead band 5 us, friction N at the jaws; pads stiffer than calibrated; only with "rough grip"
CASES = {                                        # share of the stall torque at the same current, error for full torque, play, rough grip
    "as assumed": (1.0, p.FULL_ERR, 0.0, False),
    "torque -30 %": (0.7, p.FULL_ERR, 0.0, False),
    "error 6 deg": (1.0, math.radians(6), 0.0, False),
    "play 1 deg": (1.0, p.FULL_ERR, math.radians(1), False),
    "rough grip": (1.0, p.FULL_ERR, 0.0, True),
    "all": (0.7, math.radians(6), math.radians(1), True),
}
CASE = "as assumed"                              # of this process


def build(out):
    subprocess.run(["c++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-missing-field-initializers", "-shared", "-fPIC",
                    f"-I{CORE}/include", f"-I{CORE}/model", str(HERE / "arm_lib.cpp"), *map(str, sorted(CORE.glob("*.cpp"))), "-o", str(out)], check=True)


def library(path):
    lib = C.CDLL(str(path))
    lib.rig_new.restype = C.c_void_p
    lib.rig_send.argtypes = [C.c_void_p, C.c_char_p]
    lib.rig_tick.argtypes = [C.c_void_p, C.c_float, F7, C.c_float, C.POINTER(F6), F7, F6]
    lib.rig_log.argtypes, lib.rig_log.restype = [C.c_void_p], C.c_char_p
    return lib


class Failed(Exception):
    pass


class Robot:
    def __init__(self, lib, frames=False, fingers=True, **world):
        self.lib, self.m = lib, mujoco.MjModel.from_xml_string(model.mjcf(**world))
        self.d = mujoco.MjData(self.m)
        self.d.qpos[self.adr("jawL")] = self.d.qpos[self.adr("jawR")] = p.GRIP_MAX / 2
        mujoco.mj_forward(self.m, self.d)
        self.rig, self.us, self.q = lib.rig_new(), F7(), F6()
        self.amps, self.state, self.out = np.zeros(7), "DISABLED", []
        self.jq = [self.adr(n) for n in ("q1", "q2", "q3", "q4", "q5", "q6")]
        self.jv = [self.m.joint(n).dofadr[0] for n in ("q1", "q2", "q3", "q4", "q5", "q6", "jawL")]
        self.log = {k: [] for k in ("t", "tau", "amps", "tcp", "want", "err", "speed", "press")}
        self.frames = [] if frames else None
        share, self.full_err, self.play, self.rough = CASES[CASE]
        self.fingers, self.rng = fingers, np.random.default_rng(1)
        self.island = [self.m.geom(f"island{n}").id for n in "LR"]
        self.iq, self.iv = [self.adr(f"island{n}") for n in "LR"], [self.m.joint(f"island{n}").dofadr[0] for n in "LR"]
        if self.rough:
            self.m.dof_frictionloss[self.m.joint("jawL").dofadr[0]] = STICK
        self.stall = STALL * share
        if self.play:                                                    # the gears become bodies of their own in front of the links
            dof = self.jv[:6]
            self.rotor, self.friction = self.m.dof_armature[dof].copy(), self.m.dof_frictionloss[dof].copy()
            self.m.dof_armature[dof], self.m.dof_frictionloss[dof] = 0.1 * self.rotor, 0
            self.gear, self.spin = self.d.qpos[self.jq].copy(), np.zeros(6)
            self.mesh = self.stall[:6] / MESH
            self.damp = 0.6 * np.sqrt(self.mesh * 0.1 * self.rotor)

    def teeth(self, tau):
        """Torque that reaches the links through the play, and one step of the gears under the motor torque tau."""
        gap = self.gear - self.d.qpos[self.jq]
        deep = np.sign(gap) * np.maximum(np.abs(gap) - self.play / 2, 0)
        push = np.where(deep != 0, self.mesh * deep + self.damp * (self.spin - self.d.qvel[self.jv[:6]]), 0.0)
        dt = self.m.opt.timestep
        w = self.spin + dt / self.rotor * (tau - push)
        self.spin = np.sign(w) * np.maximum(np.abs(w) - dt / self.rotor * self.friction, 0)
        self.gear = self.gear + dt * self.spin
        return push

    def touch(self):
        """Force on each island in the axes of its jaw, N: along x, along z, normal. And what the chips see, mT."""
        force = np.zeros((2, 3))
        one = np.zeros(6)
        for k in range(self.d.ncon):
            c = self.d.contact[k]
            for i, g in enumerate(self.island):
                if g in (c.geom1, c.geom2):
                    mujoco.mj_contactForce(self.m, self.d, k, one)
                    f = self.d.geom_xmat[g].reshape(3, 3).T @ (c.frame.reshape(3, 3).T @ one[:3]) * (1 if g == c.geom2 else -1)
                    force[i] += f[0], f[2], f[1] * (1 if i == 0 else -1)
        travel = self.d.qpos[self.iq]
        jaws = self.d.qpos[self.adr("jawL")] + self.d.qpos[self.adr("jawR")]
        cross = p.TOUCH_CROSS / (p.TOUCH_CROSS_D + jaws) ** 3
        own = REST / (1 - travel / p.TOUCH_TRAVEL) ** 3
        turn = self.d.geom_xmat[self.island[0]].reshape(3, 3).T @ EARTH
        field = np.column_stack([own * force[:, 0] / p.TOUCH_SHEAR, own * force[:, 1] / p.TOUCH_SHEAR, own - cross * REST])
        field += OFFSET + turn[[0, 2, 1]] * np.array([[1, 1, 1], [1, 1, -1]]) + self.rng.normal(0, 1, (2, 3)) * NOISE
        return force, field

    def adr(self, joint):
        return self.m.joint(joint).qposadr[0]

    def tick(self):
        """One control cycle: firmware, then 20 ms of servos and mechanics."""
        press, field = self.touch()
        field = F6(*field.ravel()) if self.fingers else None
        self.state = STATES[self.lib.rig_tick(self.rig, DT, F7(*self.amps), 6.0, field, self.us, self.q)]
        us = np.array(self.us)
        want = (us - 1500) / US_PER_RAD
        want[6] = (us[6] - GRIP_US[0]) / US_PER_RAD                      # of the pinion
        taus, amps, sub = np.zeros(7), np.zeros(7), round(DT / self.m.opt.timestep)
        pads = p.TOUCH_STIFF * (PAD_OFF if self.rough else 1)
        for _ in range(sub):
            deep = self.d.qpos[self.iq]
            self.d.qfrc_applied[self.iv] = -pads * (deep + p.TOUCH_CUBIC * deep ** 3)
            x = np.append(self.d.qpos[self.jq], self.d.qpos[self.adr("jawL")] / PINION)
            w = self.d.qvel[self.jv] * np.append(np.ones(6), 1 / PINION)
            if self.play:
                x[:6], w[:6] = self.gear, self.spin
            e = want - x
            if self.rough and abs(e[6]) < DEAD:
                e[6] = 0
            u = np.where(us > 0, np.clip(e / self.full_err, -1, 1), 0.0)
            i = np.where(us > 0, np.clip(u - w / SPEED, -1, 1), 0.0)     # share of the stall current in the motor
            tau = self.stall * i
            self.d.ctrl[:6], self.d.ctrl[6] = self.teeth(tau[:6]) if self.play else tau[:6], tau[6] / PINION
            mujoco.mj_step(self.m, self.d)
            amps += np.where(us > 0, I_IDLE + (I_STALL - I_IDLE) * np.maximum(0, i * u), 0.0) / sub
            taus = np.maximum(taus, np.abs(tau))
        self.amps = amps
        g = self.log
        for k, v in (("t", self.d.time), ("tau", taus), ("amps", amps), ("press", press), ("tcp", self.tcp()), ("speed", np.abs(self.d.qvel[self.jv[:6]])),
                     ("err", self.d.qpos[self.jq] - np.array(self.q)), ("want", np.array(self.q))):
            g[k].append(v)
        if self.frames is not None and len(g["t"]) % 5 == 0:
            self.frames.append(self.shot())

    def tcp(self):
        return self.d.site("tcp").xpos.copy()

    def run(self, seconds):
        for _ in range(round(seconds / DT)):
            self.tick()

    def send(self, line, wait=True, expect="OK"):
        self.lib.rig_send(self.rig, line.encode())
        out = self.lib.rig_log(self.rig).decode().strip().splitlines()
        self.out += out
        if expect and not any(q.startswith(expect) for q in out):
            raise Failed(f"{line}: {out}")
        if wait:
            for _ in range(round(20 / DT)):
                self.tick()
                if self.state != "MOVING":
                    break
            self.need("IDLE")
        return out

    def need(self, state):
        self.out += self.lib.rig_log(self.rig).decode().strip().splitlines()
        if self.state != state:
            raise Failed(f"state {self.state}, want {state}: {self.out[-2:]}")

    def heard(self, text):
        """The line of the firmware with this text."""
        self.out += self.lib.rig_log(self.rig).decode().strip().splitlines()
        for s in reversed(self.out):
            if text in s:
                return s
        raise Failed(f"no '{text}' in {self.out[-4:]}")

    def ready(self, speed=1.0):
        self.send("ENABLE ZERO", wait=False)
        self.run(3)
        self.need("IDLE")
        self.send("CAL GRIP %.0f %.0f" % GRIP_US, wait=False)
        self.send("CAL SAVE", wait=False)
        if self.fingers:
            self.send("TOUCH ZERO", wait=False)
            self.run(0.5)
            self.heard("DONE touch zero")
        self.send(f"SPEED {speed}", wait=False)

    def array(self, key, since=0.0):
        t = np.array(self.log["t"])
        return np.array(self.log[key])[t >= since]

    def shot(self):
        if not hasattr(self, "rend"):
            self.rend = mujoco.Renderer(self.m, 300, 480)
        self.rend.update_scene(self.d, "side")
        return self.rend.render().copy()


def goto(r, x, y, z, phi=0, cmd="IK"):
    r.send(f"{cmd} {x} {y} {z} {phi} 0 0")


# ------------------------------------------------------------------ scenarios: return text for the last column, raise Failed
def hold(lib, payload, pose="0 0 0 0 0 0"):
    r = Robot(lib, payload=payload)
    r.ready(0.5)
    r.send(f"Q {pose}")
    t0 = r.d.time + 1
    r.run(6)
    r.need("IDLE")
    tau = r.array("tau", t0).mean(0) / r.stall
    if tau.max() > p.HOLD_SHORT:
        raise Failed(f"holds {tau.max():.0%} of the stall torque")
    want = r.array("want")[-1]
    a, b = want[1], want[1] + want[2]
    ideal = p.L1 + p.L2 * math.sin(a) + p.L3 * math.sin(b) + p.L4 * math.sin(b + want[4])
    note = "minutes" if tau.max() <= p.HOLD_CONT else "seconds only"
    return r, t0, f"holds for {note}, sags {(ideal - r.tcp()[2]) * 1000:.1f} mm"


def sweep(lib):
    """Full speed with the full load through every joint; the supply has to stand it."""
    r = Robot(lib, payload=p.PAYLOAD_MAX)
    r.ready()
    t0 = r.d.time
    for q in ("80 50 -60 60 40 -80", "-80 20 -20 -60 -40 80", "0 80 -80 0 0 0", "0 5 0 0 0 0"):
        r.send(f"Q {q}")
    total = r.array("amps", t0).sum(1)
    if total.max() > 12:
        raise Failed(f"servos draw {total.max():.1f} A, the 6 V module gives 12 A")
    return r, t0, f"supply peak {total.max():.1f} A, mean {total.mean():.1f} A"


def line(lib):
    r = Robot(lib, payload=0.1)
    r.ready()
    goto(r, 240, -80, 120, -30)
    r.run(1)
    t0, a = r.d.time, r.tcp()
    goto(r, 240, 80, 120, -30, "LINE")
    r.run(0.5)
    b, path = r.tcp(), r.array("tcp", t0)
    d = (b - a) / np.linalg.norm(b - a)
    off = np.linalg.norm((path - a) - np.outer((path - a) @ d, d), axis=1).max()
    if off > 0.004:
        raise Failed(f"leaves the line by {off * 1000:.1f} mm")
    return r, t0, f"leaves the line by {off * 1000:.1f} mm"


def pick(lib, frames=False, fingers=True, mass=0.05):
    r = Robot(lib, cube=(0.15, -0.06, mass), frames=frames, fingers=fingers)
    r.ready(0.6)
    r.send(f"GRIP {p.GRIP_MAX * 1000:.0f}", wait=False)
    t0 = r.d.time
    goto(r, 150, -60, 60, -90)
    goto(r, 150, -60, 17, -90, "LINE")
    r.send("GRIP 0", wait=False)                       # the firmware finds the cube by the pads, without them by the current
    r.run(3.5)
    r.heard("DONE grip holds")
    goto(r, 150, -60, 60, -90, "LINE")
    if r.d.body("cube").xpos[2] < 0.04:
        raise Failed("the cube stayed on the table")
    goto(r, 120, 120, 60, -90)
    goto(r, 120, 120, 18, -90, "LINE")
    r.send("GRIP 25", wait=False)
    r.run(1)
    goto(r, 120, 120, 60, -90, "LINE")
    r.run(0.5)
    at = r.d.body("cube").xpos
    off = math.hypot(at[0] - 0.12, at[1] - 0.12)
    if off > 0.006 or at[2] > 0.012:
        raise Failed(f"the cube is at {np.round(at * 1000)}")
    most = r.array("press", t0)[:, :, 2].max()
    if fingers and most > p.GRIP_FORCE_MAX + 1:
        raise Failed(f"presses the cube with {most:.1f} N")
    return r, t0, f"the cube lands {off * 1000:.1f} mm from the target, pressed with up to {most:.1f} N"


def heavy(lib):
    """The load slides at the usual grip: the pads feel the pull and the grip tightens."""
    r, t0, note = pick(lib, mass=p.PAYLOAD_MAX)
    return r, t0, note + ", " + r.heard("grip raised").split(": ")[1]


def over_cube(lib, **world):
    r = Robot(lib, **world)
    r.ready(0.6)
    r.send(f"GRIP {p.GRIP_MAX * 1000:.0f}", wait=False)
    goto(r, 150, -60, 60, -90)
    goto(r, 150, -60, 17, -90, "LINE")
    return r, r.d.time


def force(lib):
    """What the firmware says it presses with against the force in the contact."""
    r, t0 = over_cube(lib, cube=(0.15, -0.06, 0.05))
    worst, text = 0, []
    for want in (0.5, 1, 2, 3):
        r.send(f"GRIP 0 {want}", wait=False)
        r.run(3.5)
        real = r.array("press", r.d.time - 0.5)[:, :, 2].mean()
        worst = max(worst, abs(real - want))
        text.append(f"{want} -> {real:.2f}")
    r.heard("DONE grip holds")
    weak = [s for s in r.out if "lowering the grip" in s]
    if worst > 0.6 and not weak:
        raise Failed(f"force is off by {worst:.2f} N: " + ", ".join(text))
    return r, t0, "asked and real force, N: " + ", ".join(text) + (", the current does not allow more" if weak else "")


def sponge(lib):
    r, t0 = over_cube(lib, cube=(0.15, -0.06, 0.02), soft=400)
    r.send("GRIP 0 0.6", wait=False)
    r.run(6)
    gave = float(r.heard("DONE grip holds").split("gave ")[1].split()[0])
    squeezed = r.d.qpos[r.adr("half")] * 1000
    goto(r, 150, -60, 60, -90, "LINE")
    most = r.array("press", t0)[:, :, 2].max()
    if r.d.body("cube").xpos[2] < 0.04 or abs(gave - squeezed) > 0.7 or most > 1.5:
        raise Failed(f"height {r.d.body('cube').xpos[2] * 1000:.0f} mm, says {gave:.1f} mm, squeezed by {squeezed:.1f} mm with up to {most:.1f} N")
    return r, t0, f"says the cube gave {gave:.1f} mm, it gave {squeezed:.1f} mm, pressed with up to {most:.1f} N"


def bump(lib):
    """A fixed bar between the open fingers, the arm moves sideways."""
    r = Robot(lib, post=(0.16, 0.0))
    r.ready(0.3)
    r.send(f"GRIP {p.GRIP_MAX * 1000:.0f}", wait=False)
    goto(r, 160, 0, 60, -90)
    goto(r, 160, 0, 25, -90, "LINE")
    t0 = r.d.time
    r.send("LINE 160 25 25 -90 0 0", wait=False)
    r.run(4)
    r.need("STOPPED")
    r.heard("hit something")
    most = r.array("press", t0)[:, :, 2].max()
    return r, t0, f"stopped by touch, pressed with up to {most:.1f} N"


def stop(lib):
    r = Robot(lib, payload=p.PAYLOAD_MAX)
    r.ready()
    r.send("Q 85 40 -40 0 0 0", wait=False)
    start = r.d.time
    while np.abs(r.log["want"][-1][0]) < math.radians(45):
        r.tick()
        if r.d.time > start + 5:
            r.need("MOVING")
            raise Failed("45 deg not reached in 5 s")
    r.send("STOP", wait=False)
    t0, a = r.d.time, r.array("want")[-1]
    r.run(2)
    r.need("STOPPED")
    path = r.array("err", t0)[:, 0]
    over = math.degrees(np.abs(path).max())
    if over > 8 or np.abs(r.array("want")[-1] - a).max() > 1e-6 or r.array("speed")[-1].max() > 0.05:
        raise Failed(f"swings by {over:.1f} deg after STOP")
    return r, t0, f"swings by {over:.1f} deg after STOP"


def obstacle(lib):
    """The arm runs into a wall: the protection has to let go before the servo burns."""
    r = Robot(lib, wall=0.12)
    r.ready(0.5)
    r.send("Q 0 20 -40 0 0 0")
    t0 = r.d.time
    r.send("Q 60 20 -40 0 0 0", wait=False)
    r.run(8)
    r.need("DISABLED")
    text = "\n".join(r.out)
    if "overload of channel" not in text or "servos released" not in text:
        raise Failed(f"no overload seen: {r.out[-3:]}")
    i = next(k for k, s in enumerate(r.log["amps"]) if r.log["t"][k] > t0 and not np.any(s))
    return r, t0, f"stopped by overload, released {r.log['t'][i] - t0:.1f} s after the start of the move"


SCENARIOS = {
    "hold 200 g at full reach": lambda lib: hold(lib, 0.2),
    "hold 90 g at full reach": lambda lib: hold(lib, 0.09),
    "hold 200 g at 215 mm": lambda lib: hold(lib, 0.2, "0 60 -80 0 20 0"),
    "full speed, 200 g": sweep,
    "straight line 160 mm": line,
    "pick and place 50 g": pick,
    "pick and place 50 g, fingers unplugged": lambda lib: pick(lib, fingers=False),
    "pick and place 200 g": heavy,
    "grip force": force,
    "soft cube, 0.4 N/mm": sponge,
    "bar between the fingers": bump,
    "STOP at full speed, 200 g": stop,
    "run into a wall": obstacle,
}


def evaluate(name, path, case="as assumed"):
    global CASE
    CASE, start = case, time.time()
    try:
        r, t0, note = SCENARIOS[name](library(path))
    except Failed as e:
        return name, None, str(e), time.time() - start
    share = r.array("tau", t0) / r.stall
    a = r.array("amps", t0)
    return name, dict(peak=share[:, :6].max(0), rms=np.sqrt((share ** 2).mean(0))[:6], amps=a.sum(1).max(), one=a.max()), note, time.time() - start


def shot(lib, path):
    from PIL import Image
    r, _, _ = pick(lib, frames=True)
    n = len(r.frames)
    pictures = [r.frames[round(n * k)] for k in (0.18, 0.36, 0.46, 0.55, 0.66, 0.76, 0.86, 0.98)]
    Image.fromarray(np.vstack([np.hstack(pictures[:4]), np.hstack(pictures[4:])])).save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot")
    ap.add_argument("--only", default="")
    ap.add_argument("--worst", action="store_true")
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        so = Path(tmp) / "arm.so"
        build(so)
        if a.shot:
            shot(library(so), a.shot)
            return 0
        names = [n for n in SCENARIOS if a.only in n]
        res = {}
        jobs = int(os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", 4))       # test-remote's share of the box
        with ProcessPoolExecutor(jobs) as pool:
            if a.worst:
                todo = list(itertools.product(CASES, names))
                notes = list(pool.map(evaluate, [n for _, n in todo], [so] * len(todo), [c for c, _ in todo]))
                print("| scenario | case | peak torque of joints 1-6, % of stall | all servos, A | result |\n|---|---|---|---|---|")
                for n in names:
                    for (c, m), (_, r, note, spent) in zip(todo, notes):
                        if m == n:
                            print(f"| {n} | {c} | " + (" ".join(f"{x * 100:.0f}" for x in r["peak"]) + f" | {r['amps']:.1f} | {note} |" if r else f"| | FAILED: {note} |"))
                            print(f"{n}, {c}: {spent:.0f} s", file=sys.stderr)
                return 0
            for f in as_completed([pool.submit(evaluate, n, so) for n in names]):
                res[f.result()[0]] = f.result()
    print("| scenario | peak torque of joints 1-6, % of stall | rms, % of stall | all servos, A | one servo, A | result |\n|---|---|---|---|---|---|")
    pc = lambda v: " ".join(f"{x * 100:.0f}" for x in v)  # noqa: E731
    for n in names:
        _, r, note, spent = res[n]
        print(f"| {n} | {pc(r['peak'])} | {pc(r['rms'])} | {r['amps']:.1f} | {r['one']:.1f} | {note} |" if r else f"| {n} | | | | | FAILED: {note} |")
        print(f"{n}: {spent:.0f} s", file=sys.stderr)
    return 0 if all(r[1] for r in res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
