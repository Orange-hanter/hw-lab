"""Thin layer over solidcraft-cli: collects commands, runs them headless on a file, never talks to an open app."""
import json
import re
import os
import subprocess
import tempfile
from pathlib import Path

CLI = os.environ.get("SOLIDCRAFT_CLI", "/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli")


class Failed(RuntimeError):
    def __init__(self, text, err):
        super().__init__(text)
        self.step, self.why = (err or {}).get("step", 0), str((err or {}).get("error", ""))


class Script:
    def __init__(self):
        self.steps = []

    body = None                  # parts are modelled at the same origin, so every cut and join names its body

    def __call__(self, command, **params):
        if command in ("solid.hole", "solid.extrude", "solid.cylinder", "solid.revolve"):
            if params.get("operation") == "new":
                self.body = params["body_name"]
            else:
                params.setdefault("targets", [self.body])
        self.steps.append({"command": command, "params": params})
        return len(self.steps) - 1

    # ---- shorthands
    def params(self, table):
        for name, (value, comment) in table.items():
            unit = {} if isinstance(value, str) else {"unit": "mm"}
            self("parameters.add", name=name, expression=str(value), comment=comment, **unit)

    def part(self, name, number, desc, material=None, purchased=False, parent="root"):
        self("component.create", name=name, parent=parent, activate=True)
        self.meta(name, number, desc, material, purchased)

    def meta(self, name, number, desc, material=None, purchased=False):
        kw = {"material": material} if material else {}
        self("component.metadata.set", component=name, part_number=number, description=desc,
             bom_type="purchased" if purchased else "normal", **kw)

    def sketch(self, name, *shapes, plane="XY", offset=None):
        kw = {"offset": offset} if offset is not None else {}
        self("sketch.create", plane=plane, name=name, **kw)
        for s in shapes:
            self(s[0], **s[1])
        if any(s[0] in ("sketch.line", "sketch.slot.overall") for s in shapes):
            self("sketch.auto_constrain")
        self("sketch.finish")

    def extrude(self, sketch, name, distance, op="join", **kw):
        self("solid.extrude", sketch=sketch, name=name, distance=distance, operation=op, **kw)

    def revolve(self, sketch, name, op="new", **kw):
        self("solid.revolve", sketch=sketch, axis="Z", name=name, operation=op, **kw)

    def hole(self, name, position, diameter, **kw):
        self("solid.hole", position=position, diameter=diameter, name=name, **kw)

    def polar(self, features, name, count, axis="Z", **kw):
        self("solid.pattern.circular", features=features, axis=axis, count=count, name=name, **kw)


def circle(x, y, d, **kw):
    return "sketch.circle.center", {"center": [x, y], "diameter": d, **kw}


def poly(*pts):
    return "sketch.line", {"points": [list(q) for q in pts], "closed": True}


def rect(x0, y0, x1, y1):
    return poly((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def turned(*pts):
    """Half section (radius, height) for a revolve about Z, drawn on XZ, where the sketch y runs down."""
    return poly(*[(r, f"-({z})" if isinstance(z, str) else -z) for r, z in pts])


def slot(p0, p1, w):
    return "sketch.slot.overall", {"p0": list(p0), "p1": list(p1), "width": w}


def run(script, *extra, src=None, save=None, timeout=300):
    """Results of every step. A failed step or feature raises with the CLI's own message."""
    steps = script.steps if isinstance(script, Script) else script
    with tempfile.TemporaryDirectory() as tmp:
        f, out = Path(tmp) / "script.json", Path(tmp) / "out.json"
        f.write_text(json.dumps({"commands": steps}, ensure_ascii=False))
        cmd = [CLI, "run", str(f), "--results", "--quiet", "--json-out", str(out), *extra]
        cmd += ["--in", str(src)] if src else []
        cmd += ["--save", str(save)] if save else []
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
        res = json.loads(out.read_text()) if out.exists() else None
    if r.returncode:
        err = res.get("error") if isinstance(res, dict) else None
        at = f"\nstep: {json.dumps(steps[err['step'] - 1], ensure_ascii=False)[:600]}" if err and "step" in err else ""
        raise Failed(f"solidcraft-cli failed ({r.returncode}): {err or ''}\n{r.stderr[-1500:]}{at}", err)
    if r.stderr.strip():
        for line in r.stderr.strip().splitlines():
            n = re.search(r"step (\d+): (.*)", line)
            print("warn:", f"{n[2]}: {json.dumps(steps[int(n[1]) - 1], ensure_ascii=False)[:400]}" if n else line[:400])
    return res["results"] if isinstance(res, dict) and "results" in res else res


# ------------------------------------------------------------------ steps that need the ids earlier steps made
class Ref:
    def __init__(self, step, key):
        self.step, self.key = step, key


class Session:
    """Queues commands on a file. A flush runs them in batches: each takes every step whose references are known by then."""

    def __init__(self, path):
        self.path, self.queue, self.done, self.count = str(path), [], {}, 0
        self.prelude = []         # steps that open every batch
        self.skip = False         # while drafting: drop annotation steps that fail and say so

    def __call__(self, command, ref=None, after=(), **params):
        """after: references this step has to wait for without using them."""
        n = self.count
        self.count += 1
        self.queue.append((n, command, params, after))
        return Ref(n, ref) if ref else None

    def _refs(self, v):
        if isinstance(v, Ref):
            yield v
        elif isinstance(v, (dict, list, tuple)):
            for q in v.values() if isinstance(v, dict) else v:
                yield from self._refs(q)

    def _resolve(self, v):
        if isinstance(v, Ref):
            q = self.done[v.step]
            for k in v.key.split("."):
                q = q[int(k)] if isinstance(q, list) else q[k]
            return q
        if isinstance(v, dict):
            return {k: self._resolve(q) for k, q in v.items()}
        return [self._resolve(q) for q in v] if isinstance(v, (list, tuple)) else v

    def flush(self):
        while self.queue:
            for q in list(self.queue):                        # what hangs on a dropped step goes with it
                if any(self.done.get(r.step, 0) is None for r in self._refs(q[2:])):
                    self.queue.remove(q)
                    self.done[q[0]] = None
            batch = [q for q in self.queue if all(r.step in self.done for r in self._refs(q[2:]))]
            while batch:
                steps = [{"command": c, "params": self._resolve(q)} for _, c, q, _ in batch]
                try:
                    res = run(self.prelude + steps, src=self.path, save=self.path)[len(self.prelude):]
                    self.done.update({q[0]: r for q, r in zip(batch, res)})
                    break
                except Failed as e:
                    i = e.step - 1 - len(self.prelude)
                    if not self.skip or not 0 <= i < len(batch):
                        raise
                    print("SKIP", steps[i]["command"], json.dumps(steps[i]["params"], ensure_ascii=False)[:260], "\n  ->", e.why[:300])
                    self.done[batch.pop(i)[0]] = None
            self.queue = [q for q in self.queue if q[0] not in self.done]

    def ask(self, command, **params):
        self.flush()
        return run([*self.prelude, {"command": command, "params": self._resolve(params)}], src=self.path)[-1]
