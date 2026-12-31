#!/usr/bin/env python3
"""hw — KiCad project automation for hw-lab.

Wraps kicad-cli so every board gets the same checks and fab outputs, and builds
a compact text "AI pack" (netlist by net, BOM, ERC/DRC findings, requirements)
that an LLM can review without reading raw s-expressions.

Commands (PROJECT is a name under projects/ or a path to a project dir):
  new NAME            copy templates/board -> projects/NAME
  erc PROJECT         schematic ERC, report in build/
  drc PROJECT         PCB DRC with schematic parity
  bom PROJECT         export BOM and check every part against lib/parts.csv
  check PROJECT       erc + drc + bom; nonzero exit if anything is red
  pcb PROJECT         regenerate the board: gen_pcb.py with KiCad's python
  route PROJECT       Freerouting autoroute of the board (tools/kipcb/route.py)
  export PROJECT      fab package: PDF, netlist, BOM, gerbers+drill zip, pos, STEP,
                      JLC/PCBWay assembly BOM + CPL
  ai-pack PROJECT     build/ai-pack.md for AI review
  list                projects and their status files
  setup               once per clone: git hook against heavy files, git settings

Zero third-party deps: stdlib + kicad-cli (KICAD_CLI env or PATH).
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "kisch"))
from kisch import find, find_all, parse_sexp  # noqa: E402

PROJECTS = ROOT / "projects"
TEMPLATE = ROOT / "templates" / "board"
PARTS_DB = ROOT / "lib" / "parts.csv"
SHEET = TEMPLATE / "lian.kicad_wks"        # drawing frame and title block for exported PDFs

# Fields every placed symbol must carry for the BOM check (see docs/conventions.md).
BOM_FIELDS = "Reference,Value,Footprint,MPN,Manufacturer,LCSC,${QUANTITY},${DNP}"
BOM_LABELS = "Refs,Value,Footprint,MPN,Manufacturer,LCSC,Qty,DNP"


# ---------------------------------------------------------------- kicad-cli

def kicad_cli() -> str:
    exe = os.environ.get("KICAD_CLI") or shutil.which("kicad-cli")
    if not exe:
        mac = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
        exe = mac if Path(mac).exists() else None
    if not exe:
        sys.exit("kicad-cli not found: set KICAD_CLI or add it to PATH")
    return exe


def run_cli(*args: str, check: bool = False) -> subprocess.CompletedProcess:
    p = subprocess.run([kicad_cli(), *args], capture_output=True, text=True)
    # Homebrew fontconfig floods stderr with harmless warnings; keep the rest.
    p.stderr = "\n".join(l for l in p.stderr.splitlines()
                         if not l.startswith("Fontconfig"))
    if check and p.returncode != 0:
        sys.exit(f"kicad-cli {' '.join(args[:3])} failed ({p.returncode}):\n"
                 f"{p.stdout}{p.stderr}")
    return p


# ---------------------------------------------------------------- project

class Project:
    def __init__(self, arg: str):
        p = Path(arg)
        if not p.exists():
            p = PROJECTS / arg
        if p.is_file():
            p = p.parent
        pros = sorted(p.glob("*.kicad_pro")) if p.is_dir() else []
        if not pros:
            sys.exit(f"no .kicad_pro in {p}")
        self.dir = p.resolve()
        self.name = pros[0].stem
        self.pro = pros[0]
        self.sch = self.dir / f"{self.name}.kicad_sch"
        self.pcb = self.dir / f"{self.name}.kicad_pcb"
        self.build = self.dir / "build"
        self.build.mkdir(exist_ok=True)

    @property
    def rev(self) -> str:
        import json
        try:
            return json.loads(self.pro.read_text())["text_variables"].get("REV", "A")
        except Exception:
            return "A"


# ---------------------------------------------------------------- commands

def cmd_new(a) -> int:
    name = a.name
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        sys.exit("name: lowercase letters, digits, dashes")
    dst = PROJECTS / name
    if dst.exists():
        sys.exit(f"{dst} exists")
    # meta/ is only for KiCad's "New Project from Template" dialog.
    shutil.copytree(TEMPLATE, dst, ignore=shutil.ignore_patterns("meta", SHEET.name))
    for f in list(dst.rglob("*")):
        if not f.is_file():
            continue
        if "TEMPLATE" in f.name:
            f = f.rename(f.with_name(f.name.replace("TEMPLATE", name)))
        if f.suffix in {".kicad_pro", ".kicad_sch", ".kicad_pcb", ".md"}:
            t = f.read_text()
            t = t.replace("TEMPLATE", name)
            # Fresh UUIDs so two boards made from the template never collide.
            for old in sorted(set(re.findall(r"00000000-0000-4000-8000-0000000000\d\d", t))):
                t = t.replace(old, str(uuid.uuid4()))
            f.write_text(t)
    print(f"created {dst.relative_to(ROOT)}")
    print("next: fill docs/requirements.md, open the .kicad_pro in KiCad")
    return 0


def cmd_erc(a) -> int:
    p = Project(a.project)
    out = p.build / "erc.json"
    r = run_cli("sch", "erc", "--format", "json", "--severity-all",
                "--exit-code-violations", "-o", str(out), str(p.sch))
    rpt = p.build / "erc.rpt"
    run_cli("sch", "erc", "--severity-all", "-o", str(rpt), str(p.sch))
    vs = [v for _, v in _iter_violations(out)]
    errs = sum(1 for v in vs if v.get("severity") == "error")
    print(f"ERC {p.name}: {errs} error(s), {len(vs) - errs} warning(s) -> "
          f"{rpt.relative_to(ROOT) if rpt.is_relative_to(ROOT) else rpt}")
    if vs:
        _print_violations(out, limit=20)
    # Warnings are reported, not fatal: each one must be listed in docs/erc-waivers.md.
    return 1 if errs else 0


def cmd_drc(a) -> int:
    p = Project(a.project)
    if not p.pcb.exists():
        print(f"DRC {p.name}: no .kicad_pcb, skipped")
        return 0
    out = p.build / "drc.json"
    r = run_cli("pcb", "drc", "--format", "json", "--severity-all",
                "--schematic-parity", "--exit-code-violations", "-o", str(out), str(p.pcb))
    rpt = p.build / "drc.rpt"
    run_cli("pcb", "drc", "--severity-all", "--schematic-parity", "-o", str(rpt), str(p.pcb))
    n = _count_violations(out)
    print(f"DRC {p.name}: {n} issue(s) -> {rpt}")
    if n:
        _print_violations(out, limit=20)
    return 1 if r.returncode else 0


def _load_json(path: Path) -> dict:
    import json
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def _iter_violations(path: Path):
    d = _load_json(path)
    for sheet in d.get("sheets", []):
        for v in sheet.get("violations", []):
            yield sheet.get("path", "/"), v
    for key in ("violations", "unconnected_items", "schematic_parity"):
        for v in d.get(key, []):
            yield key, v


def _count_violations(path: Path) -> int:
    return sum(1 for _ in _iter_violations(path))


def _print_violations(path: Path, limit: int = 20) -> None:
    for i, (where, v) in enumerate(_iter_violations(path)):
        if i >= limit:
            print(f"  ... see {path}")
            break
        items = "; ".join(it.get("description", "") for it in v.get("items", []))
        print(f"  [{v.get('severity')}] {v.get('type')}: {v.get('description')} | {items}")


def load_parts() -> dict[str, dict]:
    if not PARTS_DB.exists():
        return {}
    with PARTS_DB.open(newline="") as f:
        return {r["mpn"].strip(): r for r in csv.DictReader(f) if r.get("mpn", "").strip()}


def export_bom(p: Project) -> list[dict]:
    out = p.build / f"{p.name}-bom.csv"
    r = run_cli("sch", "export", "bom", "--fields", BOM_FIELDS, "--labels", BOM_LABELS,
                "--group-by", "Value,Footprint,MPN", "--ref-range-delimiter", "",
                "-o", str(out), str(p.sch), check=True)
    # Duplicate references are not an ERC error in kicad-cli; the netlist silently
    # merges both symbols into one. The BOM exporter is the only place that warns.
    p.annotation_error = "annotation errors" in (r.stdout + r.stderr)
    with out.open(newline="") as f:
        return list(csv.DictReader(f))


def cmd_bom(a) -> int:
    p = Project(a.project)
    rows = export_bom(p)
    parts = load_parts()
    problems = []
    if getattr(p, "annotation_error", False):
        problems.append("annotation errors (duplicate or missing references)")
    generic = []
    for r in rows:
        refs = r["Refs"]
        if r.get("DNP", "").strip() or refs.startswith("#"):
            continue
        # Mechanical-only items (mounting holes, fiducials, test points) need no MPN.
        if re.match(r"^(H|FID|TP|MH|LOGO|JP)\d", refs):
            continue
        mpn = r.get("MPN", "").strip()
        if not r.get("Footprint", "").strip():
            problems.append(f"{refs}: no footprint")
        if not mpn:
            # Jellybean passives are chosen at ordering time (JLC basic parts etc.);
            # Value + Footprint is the spec. Everything else needs an MPN.
            if re.match(r"^(R|C|L|FB)\d", refs) and r.get("Footprint", "").strip():
                generic.append(refs)
            else:
                problems.append(f"{refs} ({r['Value']}): no MPN")
            continue
        db = parts.get(mpn)
        if not db:
            problems.append(f"{refs}: MPN {mpn} not in lib/parts.csv")
        elif db.get("status", "active") not in ("active", ""):
            problems.append(f"{refs}: MPN {mpn} status={db['status']}")
        elif db.get("footprint") and db["footprint"] != r["Footprint"]:
            problems.append(f"{refs}: footprint {r['Footprint']} != parts.csv {db['footprint']}")
    print(f"BOM {p.name}: {len(rows)} line(s), {len(problems)} problem(s), "
          f"{len(generic)} generic passive line(s) -> build/{p.name}-bom.csv")
    for x in problems:
        print(f"  {x}")
    return 1 if problems and a.strict else 0


def cmd_check(a) -> int:
    a.strict = True
    rc = 0
    for fn in (cmd_erc, cmd_drc, cmd_bom):
        rc |= fn(a)
    return rc


def cmd_export(a) -> int:
    p = Project(a.project)
    out = p.build / f"fab-rev{p.rev}"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    gerb = out / "gerbers"
    run_cli("sch", "export", "pdf", "--drawing-sheet", str(SHEET), "-o", str(out / f"{p.name}-schematic.pdf"), str(p.sch), check=True)
    run_cli("sch", "export", "netlist", "-o", str(out / f"{p.name}.net"), str(p.sch), check=True)
    export_bom(p)
    shutil.copy(p.build / f"{p.name}-bom.csv", out)
    if p.pcb.exists():
        gerb.mkdir()
        run_cli("pcb", "export", "gerbers", "-o", str(gerb), str(p.pcb), check=True)
        run_cli("pcb", "export", "drill", "--generate-map", "-o", str(gerb) + "/", str(p.pcb), check=True)
        run_cli("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both",
                "-o", str(out / f"{p.name}-pos.csv"), str(p.pcb), check=True)
        run_cli("pcb", "export", "pdf", "--layers", "F.Cu,B.Cu,F.SilkS,Edge.Cuts", "--mode-single",
                "-o", str(out / f"{p.name}-pcb.pdf"), str(p.pcb))
        if not a.no_step:
            run_cli("pcb", "export", "step", "--subst-models", "--force",
                    "-o", str(out / f"{p.name}.step"), str(p.pcb))
        jlc_files(p, out)
        z = out / f"{p.name}-rev{p.rev}-gerbers.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in sorted(gerb.iterdir()):
                zf.write(f, f.name)
    print(f"fab package -> {out}")
    for f in sorted(out.iterdir()):
        print(f"  {f.name}")
    return 0


def jlc_files(p: Project, out: Path) -> None:
    """JLCPCB/PCBWay assembly files: BOM (Comment, Designator, Footprint, LCSC Part #)
    and CPL (Designator, Mid X, Mid Y, Layer, Rotation). Rotation is KiCad's; the fab
    preview must be checked for parts whose reel orientation differs."""
    parts = load_parts()
    rows = export_bom(p)
    no_lcsc = []
    with (out / f"{p.name}-bom-jlc.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for r in rows:
            refs = r["Refs"]
            if r.get("DNP", "").strip() or refs.startswith("#") or re.match(r"^(H|FID|TP|MH|JP)\d", refs):
                continue
            mpn = r.get("MPN", "").strip()
            lcsc = r.get("LCSC", "").strip() or parts.get(mpn, {}).get("lcsc", "").strip()
            if not lcsc or lcsc.upper().startswith("TODO"):
                lcsc = ""
                no_lcsc.append(refs)
            w.writerow([mpn or r["Value"], refs.replace(" ", ","), r["Footprint"].split(":")[-1], lcsc])
    pos = out / f"{p.name}-pos.csv"
    with pos.open(newline="") as f, (out / f"{p.name}-cpl-jlc.csv").open("w", newline="") as g:
        w = csv.writer(g)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in csv.DictReader(f):
            if re.match(r"^(H|FID|TP|MH|JP)\d", r["Ref"]):
                continue
            w.writerow([r["Ref"], f"{float(r['PosX']):.3f}mm", f"{float(r['PosY']):.3f}mm",
                        "Top" if r["Side"] == "top" else "Bottom", f"{float(r['Rot']):.0f}"])
    if no_lcsc:
        print(f"JLC BOM: {len(no_lcsc)} line(s) without LCSC code (fab picks or you fill in):")
        for x in no_lcsc:
            print(f"  {x}")


def kicad_python() -> str:
    exe = os.environ.get("KICAD_PYTHON")
    mac = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"
    if not exe and Path(mac).exists():
        exe = mac
    if not exe:
        sys.exit("KiCad python not found: set KICAD_PYTHON")
    return exe


def cmd_pcb(a) -> int:
    p = Project(a.project)
    gen = p.dir / "gen_pcb.py"
    if not gen.exists():
        sys.exit(f"{gen} not found")
    return subprocess.run([kicad_python(), str(gen)], cwd=p.dir).returncode


def cmd_route(a) -> int:
    p = Project(a.project)
    return subprocess.run([kicad_python(), str(ROOT / "tools" / "kipcb" / "route.py"), str(p.pcb),
                           "--passes", str(a.passes), "--pour", a.pour, "--stitch", str(a.stitch)]
                          + (["--import-only"] if a.import_only else [])
                          ).returncode


# ---------------------------------------------------------------- ai-pack

def netlist_by_net(p: Project) -> tuple[list[tuple[str, str, str, str]], dict[str, list[str]]]:
    """Return (components, nets). Components: (ref, value, footprint, lib:part)."""
    net_path = p.build / f"{p.name}.net"
    run_cli("sch", "export", "netlist", "-o", str(net_path), str(p.sch), check=True)
    tree = parse_sexp(net_path.read_text())[0]
    comps = []
    for c in find_all(find(tree, "components") or [], "comp"):
        ref = find(c, "ref")[1]
        val = (find(c, "value") or [None, ""])[1]
        fp = (find(c, "footprint") or [None, ""])[1]
        ls = find(c, "libsource")
        lib = f"{find(ls, 'lib')[1]}:{find(ls, 'part')[1]}" if ls else ""
        comps.append((ref, val, fp, lib))
    nets: dict[str, list[str]] = {}
    for n in find_all(find(tree, "nets") or [], "net"):
        name = find(n, "name")[1]
        pins = []
        for node in find_all(n, "node"):
            ref = find(node, "ref")[1]
            pin = find(node, "pin")[1]
            fn = find(node, "pinfunction")
            pt = find(node, "pintype")
            label = f"{ref}.{pin}"
            if fn and fn[1]:
                label += f"({fn[1]})"
            if pt and pt[1]:
                label += f"[{pt[1]}]"
            pins.append(label)
        nets[name] = pins
    return comps, nets


def cmd_ai_pack(a) -> int:
    p = Project(a.project)
    cmd_erc(argparse.Namespace(project=str(p.dir)))
    cmd_drc(argparse.Namespace(project=str(p.dir)))
    comps, nets = netlist_by_net(p)
    buf = io.StringIO()
    w = buf.write
    w(f"# AI review pack: {p.name} rev {p.rev}\n\n")
    w("Generated by `hw ai-pack`. Source of truth is the KiCad project; this is a "
      "lossy text view for review. Pin notation: REF.PIN(function)[electrical type].\n\n")
    req = p.dir / "docs" / "requirements.md"
    if req.exists():
        w("## Requirements\n\n" + req.read_text().strip() + "\n\n")
    w(f"## Components ({len(comps)})\n\n| Ref | Value | Footprint | Symbol |\n|---|---|---|---|\n")
    for ref, val, fp, lib in sorted(comps, key=lambda c: _refkey(c[0])):
        w(f"| {ref} | {val} | {fp} | {lib} |\n")
    single = {k: v for k, v in nets.items() if len(v) == 1}
    w(f"\n## Nets ({len(nets)}, single-pin: {len(single)})\n\n")
    for name in sorted(nets, key=lambda n: (n.startswith("Net-("), n)):
        w(f"- `{name}`: {', '.join(nets[name])}\n")
    if single:
        w("\n### Single-pin nets (likely unconnected or label typo)\n\n")
        for k, v in single.items():
            w(f"- `{k}`: {v[0]}\n")
    for kind in ("erc", "drc"):
        js = p.build / f"{kind}.json"
        vs = list(_iter_violations(js)) if js.exists() else []
        w(f"\n## {kind.upper()} ({len(vs)})\n\n")
        for where, v in vs[:200]:
            items = "; ".join(it.get("description", "") for it in v.get("items", []))
            w(f"- [{v.get('severity')}] {v.get('type')}: {v.get('description')} — {items}\n")
    w("\n## Review checklist\n\nApply `ai/checklists/review-checklist.md` and "
      "`ai/prompts/schematic-review.md` to the data above.\n")
    out = p.build / "ai-pack.md"
    out.write_text(buf.getvalue())
    print(f"ai-pack -> {out} ({len(comps)} parts, {len(nets)} nets, {out.stat().st_size} bytes)")
    return 0


def _refkey(ref: str):
    m = re.match(r"([A-Za-z#]+)(\d*)", ref)
    return (m.group(1), int(m.group(2) or 0)) if m else (ref, 0)


def cmd_list(a) -> int:
    for d in sorted(PROJECTS.iterdir()):
        if d.is_dir() and list(d.glob("*.kicad_pro")):
            print(f"{d.name:30s} {'pcb' if list(d.glob('*.kicad_pcb')) else '   '}")
    idx = PROJECTS / "INDEX.md"
    if idx.exists():
        print(f"\nexternal projects: {idx.relative_to(ROOT)}")
    return 0


def cmd_setup(a) -> int:
    for key, value in (("core.hooksPath", "tools/git/hooks"), ("fetch.prune", "true"),
                       ("diff.algorithm", "histogram"), ("merge.conflictStyle", "zdiff3")):
        subprocess.run(["git", "-C", str(ROOT), "config", "--local", key, value], check=True)
        print(f"git config {key} = {value}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(prog="hw", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("new"); s.add_argument("name"); s.set_defaults(fn=cmd_new)
    for name, fn in (("erc", cmd_erc), ("drc", cmd_drc), ("check", cmd_check),
                     ("ai-pack", cmd_ai_pack)):
        s = sub.add_parser(name); s.add_argument("project"); s.set_defaults(fn=fn)
    s = sub.add_parser("bom"); s.add_argument("project")
    s.add_argument("--strict", action="store_true", help="nonzero exit on problems")
    s.set_defaults(fn=cmd_bom)
    s = sub.add_parser("export"); s.add_argument("project")
    s.add_argument("--no-step", action="store_true"); s.set_defaults(fn=cmd_export)
    s = sub.add_parser("list"); s.set_defaults(fn=cmd_list)
    s = sub.add_parser("setup"); s.set_defaults(fn=cmd_setup)
    s = sub.add_parser("pcb"); s.add_argument("project"); s.set_defaults(fn=cmd_pcb)
    s = sub.add_parser("route"); s.add_argument("project")
    s.add_argument("--passes", type=int, default=10)
    s.add_argument("--pour", default="GND", help="net poured on F.Cu/B.Cu ('' = none), or bands NET:y0-y1,NET2:y2-y3")
    s.add_argument("--stitch", type=float, default=0, help="pour stitching via pitch, mm")
    s.add_argument("--import-only", action="store_true"); s.set_defaults(fn=cmd_route)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
