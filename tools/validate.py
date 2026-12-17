#!/usr/bin/env python3
"""Static checks that catch the mistakes the game only reports in the content log."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
BP, RP = ROOT / "BP", ROOT / "RP"
errors = []
def err(m): errors.append(m)
def load(p):
    try: return json.loads(p.read_text())
    except Exception as e: err(f"{p.relative_to(ROOT)}: invalid JSON ({e})"); return None

for p in ROOT.glob("**/*.json"):
    if "tools/vanilla" in str(p): continue
    load(p)

UUIDS = {
 "BP header": "7f3a1c2e-9b4d-4a61-8e35-2c9d1b6f4a10", "BP data": "1b8e5d47-3c2a-4f90-a7b6-5d2e8c1f9b34",
 "BP script": "4c9f2a61-8d73-4b05-9e12-6a7f3d8b2c51", "RP header": "9d2b7e14-6a35-4c88-b1f0-3e5a7c9d2b48",
 "RP module": "3e6a9f52-1c74-4d0b-8a93-7b4e2f6c1d05"}
bpm, rpm = load(BP/"manifest.json"), load(RP/"manifest.json")
if bpm and rpm:
    got = [bpm["header"]["uuid"], bpm["modules"][0]["uuid"], bpm["modules"][1]["uuid"], rpm["header"]["uuid"], rpm["modules"][0]["uuid"]]
    for (k, v), g in zip(UUIDS.items(), got):
        if v != g: err(f"UUID mismatch {k}: {g}")
    if len(set(got)) != 5: err("UUIDs must be unique")
    if not any(d.get("uuid") == UUIDS["RP header"] for d in bpm["dependencies"]): err("BP lacks RP dependency")
    if not any(d.get("module_name") == "@minecraft/server" and d["version"] == "2.0.0" for d in bpm["dependencies"]): err("server module not pinned 2.0.0")
    if bpm["header"]["min_engine_version"] != rpm["header"]["min_engine_version"]: err("min_engine_version differs")
    if not (BP/bpm["modules"][1]["entry"]).exists(): err("script entry missing")

# identifiers must match across BP/RP
item = load(BP/"items/gravebind.json"); att = load(RP/"attachables/gravebind.attachable.json")
ent = load(BP/"entities/grave_wave.json"); cl = load(RP/"entity/grave_wave.entity.json")
if item and att and item["minecraft:item"]["description"]["identifier"] != att["minecraft:attachable"]["description"]["identifier"]:
    err("item/attachable identifier mismatch")
if ent and cl and ent["minecraft:entity"]["description"]["identifier"] != cl["minecraft:client_entity"]["description"]["identifier"]:
    err("entity/client entity identifier mismatch")

# every reference inside the attachable/client entities must resolve
geo_ids, anim_ids, ctrl_ids, rc_ids = set(), set(), set(), set()
for p in (RP/"models").glob("**/*.json"):
    j = load(p)
    for g in (j or {}).get("minecraft:geometry", []): geo_ids.add(g["description"]["identifier"])
for p in (RP/"animations").glob("*.json"):
    anim_ids |= set((load(p) or {}).get("animations", {}))
for p in (RP/"animation_controllers").glob("*.json"):
    ctrl_ids |= set((load(p) or {}).get("animation_controllers", {}))
for p in (RP/"render_controllers").glob("*.json"):
    rc_ids |= set((load(p) or {}).get("render_controllers", {}))
particle_ids = {(load(p) or {})["particle_effect"]["description"]["identifier"] for p in (RP/"particles").glob("*.json")}
sounds = set((load(RP/"sounds/sound_definitions.json") or {}).get("sound_definitions", {}))

def check_desc(name, d):
    for k, v in d.get("geometry", {}).items():
        if v not in geo_ids: err(f"{name}: geometry {v} not found")
    for k, v in d.get("animations", {}).items():
        if v not in anim_ids | ctrl_ids and not v.startswith(("animation.player.", "controller.animation.player.", "controller.animation.humanoid", "animation.humanoid", "animation.armor", "controller.animation.persona", "controller.animation.armor", "animation.player")) and not v.startswith(("animation.", "controller.")) : err(f"{name}: animation {v} not found")
        if v.startswith(("animation.gravebind", "animation.grave_wave", "animation.player.gravebind", "controller.animation.gravebind", "controller.animation.player.gravebind")) and v not in anim_ids | ctrl_ids:
            err(f"{name}: animation {v} not found")
    for rc in d.get("render_controllers", []):
        key = rc if isinstance(rc, str) else list(rc)[0]
        if key not in rc_ids and not key.startswith("controller.render.player"): err(f"{name}: render controller {key} not found")
    for k, v in d.get("particle_effects", {}).items():
        if v not in particle_ids: err(f"{name}: particle {v} not found")
    for k, v in d.get("textures", {}).items():
        if not (RP/(v+".png")).exists() and not v.startswith(("textures/entity/steve", "textures/misc/")) and "cape" not in v: err(f"{name}: texture {v}.png missing")
if att: check_desc("attachable", att["minecraft:attachable"]["description"])
if cl: check_desc("grave_wave client", cl["minecraft:client_entity"]["description"])
pl = load(RP/"entity/player.entity.json")
if pl:
    pd = pl["minecraft:client_entity"]["description"]
    if not any("gravebind_ctrl" in a for a in pd["scripts"]["animate"] if isinstance(a, dict)): err("player not patched")
    for k in ("gravebind_idle", "gravebind_windup", "gravebind_slam", "gravebind_recover", "gravebind_ctrl"):
        if pd["animations"].get(k) not in anim_ids | ctrl_ids: err(f"player anim {k} unresolved")

# controllers: every short name used must be declared in the description
for p in (RP/"animation_controllers").glob("*.json"):
    j = load(p) or {}
    for cid, c in j.get("animation_controllers", {}).items():
        decl = None
        if cid == "controller.animation.gravebind": decl = set(att["minecraft:attachable"]["description"]["animations"])
        if cid == "controller.animation.player.gravebind": decl = set(pl["minecraft:client_entity"]["description"]["animations"])
        for sname, st in c["states"].items():
            for a in st.get("animations", []):
                n = a if isinstance(a, str) else list(a)[0]
                if decl is not None and n not in decl: err(f"{cid}.{sname}: animation '{n}' not declared")
            for t in st.get("transitions", []):
                if list(t)[0] not in c["states"]: err(f"{cid}.{sname}: transition to unknown state")
            for pe in st.get("particle_effects", []):
                if decl is not None and pe["effect"] not in att["minecraft:attachable"]["description"]["particle_effects"]: err(f"{cid}: particle {pe['effect']} undeclared")

# bones used by animations must exist in the geometry
bones = set()
for g in (load(RP/"models/attachables/gravebind.geo.json") or {}).get("minecraft:geometry", []):
    bones |= {b["name"] for b in g["bones"]}
for aid, a in (load(RP/"animations/gravebind.animation.json") or {}).get("animations", {}).items():
    for b in a.get("bones", {}):
        if b not in bones: err(f"{aid}: bone {b} not in geometry")

# sounds + texts
for s, v in (load(RP/"sounds/sound_definitions.json") or {}).get("sound_definitions", {}).items():
    for snd in v["sounds"]:
        if not (RP/(snd["name"]+".ogg")).exists(): err(f"sound file for {s} missing")
src = "\n".join(p.read_text() for p in (BP/"scripts").glob("*.js"))
for m in re.findall(r'playSound\("([^"]+)"', src):
    if m not in sounds: err(f"script plays undefined sound {m}")
for m in re.findall(r'spawnParticle\("([^"]+)"', src):
    if m not in particle_ids: err(f"script spawns undefined particle {m}")
for lang in ("en_US", "id_ID"):
    t = (RP/f"texts/{lang}.lang").read_text()
    if "item.grave:gravebind=" not in t: err(f"{lang}: item name missing")
if re.search(r"setInterval", src): err("setInterval used")
# item sanity
if item:
    c = item["minecraft:item"]["components"]
    # use_modifiers alone does not make an item usable; a food component provides the use behaviour.
    if "minecraft:food" not in c: err("item needs minecraft:food (use_modifiers alone cannot start a use)")
    cfg = (BP/"scripts/config.js").read_text()
    m = re.search(r"CHARGE_TICKS = (\d+)", cfg)
    if not m or c["minecraft:use_modifiers"]["use_duration"] * 20 <= int(m.group(1)): err("use_duration must be far longer than CHARGE_TICKS (never completes, never consumed)")
# attachable bones must be bound to the hand or the model is invisible/misplaced
for g in (load(RP/"models/attachables/gravebind.geo.json") or {}).get("minecraft:geometry", []):
    root = [b for b in g["bones"] if b["name"] == "root"]
    if not root or "binding" not in root[0]: err(g["description"]["identifier"] + ": root bone has no hand binding")
# texture dimensions
from PIL import Image
for path, size in (("textures/entity/gravebind.png", (64, 64)), ("textures/items/gravebind.png", (64, 384))):
    if Image.open(RP/path).size != size: err(f"{path} size != {size}")
print("\n".join(errors) if errors else "validate: OK")
sys.exit(1 if errors else 0)
