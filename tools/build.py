#!/usr/bin/env python3
"""Validates, then zips BP+RP into dist/Gravebind.mcaddon (and the two .mcpack files)."""
import subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
if subprocess.run([sys.executable, str(ROOT/"tools/validate.py")]).returncode: sys.exit(1)
dist = ROOT/"dist"; dist.mkdir(exist_ok=True)
def add(z, folder, arc):
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.name != ".DS_Store": z.write(p, f"{arc}/{p.relative_to(folder)}")
for name, parts in (("Gravebind2.mcaddon", (("BP", "Gravebind2_BP"), ("RP", "Gravebind2_RP"))),
                    ("Gravebind2_BP.mcpack", (("BP", None),)), ("Gravebind2_RP.mcpack", (("RP", None),))):
    with zipfile.ZipFile(dist/name, "w", zipfile.ZIP_DEFLATED) as z:
        for src, arc in parts:
            if arc: add(z, ROOT/src, arc)
            else:
                for p in sorted((ROOT/src).rglob("*")):
                    if p.is_file(): z.write(p, p.relative_to(ROOT/src))
    print("built", dist/name, (dist/name).stat().st_size, "bytes")
