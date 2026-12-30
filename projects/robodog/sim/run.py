# /// script
# requires-python = ">=3.11"
# dependencies = ["mujoco>=3.2", "numpy", "pillow"]
# ///
"""Walk the robot in MuJoCo with the real firmware/brain/core/gait.c and report joint loads.

    uv run sim/run.py                 all scenarios, load table, exit 1 if one fails
    uv run sim/run.py --shot out.png  contact sheet of the trot (needs a GL backend)

Modelled: 250 Hz commands one cycle late in each direction, joint impedance at 2 kHz on the joint
boards, current limit, back-EMF limit at the lowest battery voltage, gear loss, rotor inertia,
IMU noise. Not modelled: backlash, gear and link flex, encoder error, CAN losses.
"""
import argparse
import ctypes as C
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import model  # noqa: E402
from model import p  # noqa: E402

FW = HERE.parent / "firmware"
F8 = C.c_float * 8


class State(C.Structure):
    _fields_ = [(n, C.c_float) for n in ("roll", "pitch", "wx", "wy", "wz")] + [("q", F8), ("dq", F8)]


class Cmd(C.Structure):
    _fields_ = [(n, C.c_float) for n in ("vx", "wz", "height")]


class JCmd(C.Structure):
    _fields_ = [(n, C.c_float) for n in ("q", "dq", "kp", "kd", "tau")]


def load_lib():
    so = Path(tempfile.mkdtemp()) / "gait.so"
    subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-shared", "-fPIC", f"-I{FW}/common",
                    str(FW / "brain/core/gait.c"), "-lm", "-o", str(so)], check=True)
    lib = C.CDLL(str(so))
    lib.dog_step.argtypes = [C.c_void_p, C.POINTER(State), C.POINTER(Cmd), C.c_float, C.POINTER(JCmd * 8)]
    return lib


LIB = load_lib()


class Robot:
    def __init__(self, seed=0, **world):
        self.m = mujoco.MjModel.from_xml_string(model.mjcf(seed=seed, **world))
        self.d = mujoco.MjData(self.m)
        self.rng = np.random.default_rng(seed)
        self.ctx = C.create_string_buffer(512)
        LIB.dog_init(self.ctx)
        k = -2 * math.acos((p.STAND_H - p.FOOT_R) / (p.L1 + p.L2))
        self.d.qpos[7:] = [-k / 2, k] * 4
        mujoco.mj_forward(self.m, self.d)
        self.out = (JCmd * 8)()                      # zero gains until the first command arrives
        self.cmds = [np.zeros((8, 5))] * 2           # transport delay
        self.log = {k: [] for k in ("t", "tau", "dq", "iq", "pel", "z", "x", "rpy", "wz", "vx")}

    def rpy(self):
        w, x, y, z = self.d.qpos[3:7]
        return (math.atan2(2 * (w * x + y * z), 1 - 2 * (x * x + y * y)),
                math.asin(max(-1, min(1, 2 * (w * y - z * x)))),
                math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z)))

    def measure(self):
        r, pi_, _ = self.rpy()
        n = self.rng.normal
        g = self.d.qvel[3:6] + n(0, 0.02, 3)
        return State(r + n(0, 0.005), pi_ + n(0, 0.005), *g, F8(*self.d.qpos[7:]),
                     F8(*(self.d.qvel[6:] + n(0, 0.05, 8))))

    def run(self, seconds, vx=0.0, wz=0.0, push=None, frames=None):
        """push = (t, (Fx, Fy), s): force on the body for s seconds."""
        dt, sub = 1 / p.CTRL_HZ, round(1 / p.CTRL_HZ / self.m.opt.timestep)
        base = mujoco.mj_name2id(self.m, mujoco.mjtObj.mjOBJ_BODY, "base")
        cmd = Cmd(vx, wz, p.STAND_H)
        seen = self.measure()
        for k in range(round(seconds / dt)):
            now = self.measure()
            LIB.dog_step(self.ctx, C.byref(seen), C.byref(cmd), dt, C.byref(self.out))
            seen = now
            self.cmds = [self.cmds[1], np.array([[c.q, c.dq, c.kp, c.kd, c.tau] for c in self.out])]
            q, dq, kp, kd, ff = self.cmds[0].T
            pushed = push and push[0] <= k * dt < push[0] + push[2]
            self.d.xfrc_applied[base, :2] = push[1] if pushed else (0, 0)
            for _ in range(sub):
                w = self.d.qvel[6:].copy()
                tau = ff + kp * (q - self.d.qpos[7:]) + kd * (dq - w)
                wm = w * p.RATIO
                # q-axis current: gear loss works against the motor when it drives, helps when it is driven
                eff = np.where(tau * w >= 0, p.GEAR_EFF, 1 / p.GEAR_EFF)
                iq = tau / (p.RATIO * p.KT * eff)
                bemf = p.POLE_PAIRS * p.FLUX * wm
                vlim = 0.95 * p.VBAT_MIN / math.sqrt(3)
                iq = np.clip(iq, (-vlim - bemf) / p.R_PH, (vlim - bemf) / p.R_PH)
                iq = np.clip(iq, -p.I_PEAK, p.I_PEAK)
                self.d.ctrl[:] = iq * p.RATIO * p.KT * eff
                mujoco.mj_step(self.m, self.d)
            pel = 1.5 * p.R_PH * iq ** 2 + p.KT * iq * wm
            g = self.log
            for key, val in (("t", self.d.time), ("tau", self.d.ctrl.copy()), ("dq", w), ("iq", iq),
                             ("pel", pel.sum()), ("z", self.d.qpos[2]), ("x", self.d.qpos[:2].copy()),
                             ("rpy", self.rpy()), ("wz", self.d.qvel[5]), ("vx", self.vx())):
                g[key].append(val)
            if frames is not None and k in frames:
                frames[k] = self.shot()

    def vx(self):
        r = np.zeros(9)
        mujoco.mju_quat2Mat(r, self.d.qpos[3:7])
        return r.reshape(3, 3)[:, 0] @ self.d.qvel[:3]

    def shot(self):
        if not hasattr(self, "rend"):
            self.rend = mujoco.Renderer(self.m, 300, 480)
        self.rend.update_scene(self.d, "side")
        return self.rend.render().copy()


WALK = [(1, {}), (6, dict(vx=0.3))]
# Turning is done by skidding feet and reaches 55-75 % of the command, see docs/requirements.md.
SCENARIOS = {   # name: (world, [(seconds, kwargs)], (vx, wz) expected over the last 2 s, None = any)
    "stand": ({}, [(3, {})], (0, 0)),
    "trot 0.3 m/s": ({}, WALK, (0.3, 0)),
    "trot 0.6 m/s": ({}, [(1, {}), (6, dict(vx=0.6))], (0.6, 0)),
    "backwards 0.3 m/s": ({}, [(1, {}), (6, dict(vx=-0.3))], (-0.3, 0)),
    "turn, command 0.5 rad/s": ({}, [(1, {}), (6, dict(wz=0.5))], (0, 0.35)),
    "arc, command 0.3 m/s, 0.3 rad/s": ({}, [(1, {}), (6, dict(vx=0.3, wz=0.3))], (0.3, 0.17)),
    "turn, command 0.5 rad/s, mu 1.0": (dict(friction=1.0), [(1, {}), (6, dict(wz=0.5))], (0, 0.35)),
    "0.4 m/s, stick fully sideways": (dict(friction=1.0), [(1, {}), (6, dict(vx=0.4, wz=0.8))], (0.4, None)),
    "walk and stop": ({}, [(1, {}), (3, dict(vx=0.4)), (3, {})], (0, 0)),
    "+30% body mass": (dict(mass_scale=1.3), WALK, (0.3, 0)),
    "slippery, mu 0.5": (dict(friction=0.5), WALK, (0.3, 0)),
    "8 mm steps": (dict(rough=0.008), WALK, (0.3, 0)),
    "slope 6 deg": (dict(tilt_deg=6), WALK, (0.3, 0)),
    "side push 1.2 N*s": ({}, [(1, {}), (6, dict(vx=0.3, push=(2, (0, 12), 0.1)))], (0.3, 0)),
}


def evaluate(name):
    world, segments, (vx, wz) = SCENARIOS[name]
    r = Robot(**world)
    for sec, kw in segments:
        r.run(sec, **kw)
    a = {k: np.array(v) for k, v in r.log.items()}
    tail, walk = a["t"] > a["t"][-1] - 2.0, a["t"] > 1.0
    tilt = np.abs(a["rpy"][:, :2]).max()
    v, w = a["vx"][tail].mean(), a["wz"][tail].mean()
    tau, iq = a["tau"][walk], a["iq"][walk]
    res = dict(tilt=math.degrees(tilt), v=v, w=w, peak=np.abs(tau).max(),
               rms_hip=np.sqrt((tau[:, 0::2] ** 2).mean(0)).max(),
               rms_knee=np.sqrt((tau[:, 1::2] ** 2).mean(0)).max(),
               irms=np.sqrt((iq ** 2).mean(0)).max(), dq=np.abs(a["dq"][walk]).max(),
               loss=1.5 * p.R_PH * (iq ** 2).mean(0).max(), pel=a["pel"][walk].mean())
    bad = []
    if tilt > 0.6 or a["z"][-1] < 0.6 * p.STAND_H:
        bad.append("fell")
    if abs(v - vx) > max(0.08, 0.25 * abs(vx)):
        bad.append(f"vx {v:.2f}, want {vx}")
    if wz is not None and abs(w - wz) > max(0.05, 0.15 * abs(wz)):
        bad.append(f"wz {w:.2f}, want {wz}")
    limit = p.I_SHORT if wz != 0 or world.get("tilt_deg") else p.I_CONT   # bounded in time by the thermal model
    if res["irms"] > limit:
        bad.append(f"rms current {res['irms']:.1f} A > {limit}")
    return name, res, bad


def shot(path):
    from PIL import Image
    r = Robot()
    r.run(1)
    ks = dict.fromkeys(range(500, 580, 10))
    r.run(2.5, vx=0.5, frames=ks)
    ims = list(ks.values())
    Image.fromarray(np.vstack([np.hstack(ims[:4]), np.hstack(ims[4:8])])).save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.shot:
        shot(a.shot)
        return 0
    print(f"mass {p.M_TOTAL:.2f} kg, ratio {p.RATIO}, joint torque peak {p.TAU_PEAK:.2f} / "
          f"continuous {p.TAU_CONT:.2f} N*m\n")
    print("| scenario | v, m/s | wz, rad/s | tilt max, deg | peak tau, N*m | rms hip / knee, N*m | rms Iq, A "
          "| copper loss, W | joint speed, rad/s | motor power, W | result |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    failed = 0
    jobs = int(os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", 4))       # test-remote's share of the box
    with ProcessPoolExecutor(jobs) as pool:
        for name, r, bad in pool.map(evaluate, [n for n in SCENARIOS if a.only in n]):
            failed += bool(bad)
            print(f"| {name} | {r['v']:.2f} | {r['w']:.2f} | {r['tilt']:.1f} | {r['peak']:.2f} | "
                  f"{r['rms_hip']:.2f} / {r['rms_knee']:.2f} | {r['irms']:.1f} | {r['loss']:.1f} | {r['dq']:.1f} | "
                  f"{r['pel']:.0f} | {'; '.join(bad) or 'ok'} |", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
