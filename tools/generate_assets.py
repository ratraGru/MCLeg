#!/usr/bin/env python3
"""Generates every derived asset (geometry, textures, animations, controllers, sounds).
Design follows 'Spesifikasi Visual & VFX Gravebind'. Re-run after tweaking constants."""
import json, math, random, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
RP = ROOT / "RP"
random.seed(11); np.random.seed(11)

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n")

# =============================================================== MODEL DEFINITION
# Units: Bedrock pixels (16 = 1 block). Hand (grip) is at y ~ 0. Total length ~2.8 blocks.
# kind: iron | grip | gem | cloth | blade.  glow=True -> also in the emissive pass.
def C(bone, origin, size, kind="iron", rot=None, pivot=None, glow=False, name=""):
    return dict(bone=bone, origin=origin, size=size, kind=kind, rot=rot, pivot=pivot, glow=glow, name=name)

CUBES = [
    # --- shaft: pommel, long pole (grip wrap at the bottom), collar rings
    C("shaft", [-1.5, -11, -1.5], [3, 3, 3], "iron", name="pommel"),
    C("shaft", [-1, -8, -1], [2, 37, 2], "grip", name="pole"),
    C("shaft", [-1.5, 5, -1.5], [3, 2, 3], "iron", name="grip_cap"),
    C("shaft", [-1.5, -8.5, -1.5], [3, 1, 3], "iron", name="grip_end"),
    # --- head block + gem (front and back)
    C("head", [-2.5, 27, -2], [5, 8, 4], "blade", glow=True, name="head"),
    C("head", [-1.5, 29.5, -3], [3, 4, 1], "gem", glow=True, name="gem_front"),
    C("head", [-1.5, 29.5, 2], [3, 4, 1], "gem", glow=True, name="gem_back"),
    # short curved spike to the left
    C("head", [-9.5, 29, -1], [7, 4, 2], "blade", rot=[0, 0, 10], pivot=[-2.5, 31, 0], glow=True, name="spike1"),
    C("head", [-15, 27.2, -0.75], [6, 2, 2], "blade", rot=[0, 0, 28], pivot=[-9.5, 30, 0], glow=True, name="spike2"),
    # --- long blade to the right, 3 curved segments (+ tip)
    C("blade_base", [2.5, 28.5, -1.5], [12, 6, 3], "blade", rot=[0, 0, -5], pivot=[2.5, 31.5, 0], glow=True, name="segA"),
    C("blade_tip", [14, 27.5, -1.25], [10, 5, 3], "blade", glow=True, name="segB"),
    C("blade_tip", [24, 25.5, -1], [8, 4, 2], "blade", rot=[0, 0, -16], pivot=[24, 29, 0], glow=True, name="segC"),
    C("blade_tip", [31.2, 22.5, -0.75], [6, 2, 2], "blade", rot=[0, 0, -34], pivot=[31, 26, 0], glow=True, name="tip"),
    # --- cloth: wrap band + 3 ragged strips, hanging asymmetrically
    C("cloth", [-1.75, 22, -1.75], [4, 3, 4], "cloth", name="wrap"),
    C("cloth", [-4, 8, -0.5], [2, 15, 1], "cloth", rot=[0, 0, 8], pivot=[-2, 23, 0], name="strip1"),
    C("cloth", [1.5, 12, -1], [2, 11, 1], "cloth", rot=[0, 0, -6], pivot=[2, 23, 0], name="strip2"),
    C("cloth", [-2.5, 14, 0.5], [2, 9, 1], "cloth", rot=[0, 0, 15], pivot=[-1, 23, 0], name="strip3"),
]
BONES = {  # name: (parent, pivot, bone rotation)
    "root": (None, [0, 0, 0], None),
    "shaft": ("root", [0, 29, 0], None),
    "head": ("root", [0, 31, 0], None),
    "blade_base": ("root", [2.5, 31.5, 0], None),
    "blade_tip": ("blade_base", [14, 30.5, 0], [0, 0, -12]),
    "cloth": ("root", [0, 23, 0], None),
}
LOCATORS = {"blade_tip": {"blade_tip": [36, 21, 0]}, "head": {"gem": [0, 31.5, -3]}}
GLOW_INFLATE = 0.03

def footprint(size):
    w, h, d = size
    return 2 * (d + w), d + h

def pack_uvs():
    """First-fit on an occupancy grid so small pieces fill the gaps next to the tall pole."""
    import math as _m
    grid = np.zeros((64, 64), bool)
    order = sorted(range(len(CUBES)), key=lambda i: -(footprint(CUBES[i]["size"])[0] * footprint(CUBES[i]["size"])[1]))
    for i in order:
        fw, fh = [int(_m.ceil(v)) for v in footprint(CUBES[i]["size"])]
        placed = False
        for y in range(0, 64 - fh + 1):
            for x in range(0, 64 - fw + 1):
                if not grid[y:y + fh, x:x + fw].any():
                    grid[y:y + fh, x:x + fw] = True
                    CUBES[i]["uv"] = [x, y]; placed = True; break
            if placed: break
        assert placed, "UV atlas overflow: " + CUBES[i]["name"]
pack_uvs()

def cube_json(c, glow=False):
    j = {"origin": c["origin"], "size": c["size"], "uv": c["uv"]}
    if c["rot"]: j["rotation"] = c["rot"]; j["pivot"] = c["pivot"]
    if glow: j["inflate"] = GLOW_INFLATE
    return j

def build_geometry():
    def bones(glow):
        out = []
        for name, (parent, pivot, rot) in BONES.items():
            b = {"name": name, "pivot": pivot}
            if parent: b["parent"] = parent
            if rot: b["rotation"] = rot
            if name == "root": b["binding"] = "q.item_slot_to_bone_name(c.item_slot)"
            cubes = [cube_json(c, glow) for c in CUBES if c["bone"] == name and (c["glow"] or not glow)]
            if cubes: b["cubes"] = cubes
            if not glow and name in LOCATORS: b["locators"] = LOCATORS[name]
            out.append(b)
        return out
    desc = lambda ident: {"identifier": ident, "texture_width": 64, "texture_height": 64,
                          "visible_bounds_width": 6, "visible_bounds_height": 6, "visible_bounds_offset": [0, 1, 0]}
    dump(RP / "models/attachables/gravebind.geo.json", {
        "format_version": "1.12.0",
        "minecraft:geometry": [{"description": desc("geometry.gravebind"), "bones": bones(False)},
                               {"description": desc("geometry.gravebind_glow"), "bones": bones(True)}]})

    # Energy crescent for grave:grave_wave (vertical arc, flat in Z)
    cubes, v = [], 0
    for th, (w, h) in zip([-60, -30, 0, 30, 60], [(7, 3), (7, 3), (7, 3), (7, 3), (5, 2)]):
        x = 12 * math.sin(math.radians(th)); y = 12 - 12 * math.cos(math.radians(th))
        cubes.append({"origin": [round(x - w / 2, 2), round(y - h / 2, 2), -0.5], "size": [w, h, 1], "uv": [0, v],
                      "rotation": [0, 0, th], "pivot": [round(x, 2), round(y, 2), 0]})
        v += 4
    dump(RP / "models/entity/grave_wave.geo.json", {
        "format_version": "1.12.0",
        "minecraft:geometry": [{"description": {"identifier": "geometry.grave_wave", "texture_width": 32,
            "texture_height": 32, "visible_bounds_width": 4, "visible_bounds_height": 4, "visible_bounds_offset": [0, 0, 0]},
            "bones": [{"name": "body", "pivot": [0, 0, 0], "cubes": cubes}]}]})

# =============================================================== TEXTURES
IRON = (50, 48, 54)
def faces(c):
    w, h, d = c["size"]; u, v = c["uv"]
    return {"top": (u + d, v, w, d), "bottom": (u + d + w, v, w, d), "left": (u, v + d, d, h),
            "front": (u + d, v + d, w, h), "right": (u + d + w, v + d, d, h), "back": (u + 2 * d + w, v + d, w, h)}

def shade(base, n):
    return tuple(max(0, min(255, b + n)) for b in base)

def crack(px, rect, color, alpha, glowpx=None):
    x0, y0, w, h = rect
    if w < 3 or h < 2: return
    n = max(1, w // 5)
    for _ in range(n):
        x, y = x0 + random.randint(0, w - 1), y0 + random.randint(0, h - 1)
        for _s in range(random.randint(w // 2 + 2, w + 3)):
            if x0 <= x < x0 + w and y0 <= y < y0 + h:
                px[x, y] = color + (alpha,)
                if glowpx is not None: glowpx[x, y] = (255, 45, 35, 70)
            x += random.choice([1, 1, 1, 0, -1]); y += random.choice([0, 0, 1, -1])

def make_entity_textures():
    tex = Image.new("RGBA", (64, 64), (0, 0, 0, 0)); px = tex.load()
    glow = Image.new("RGBA", (64, 64), (0, 0, 0, 0)); gx = glow.load()
    for c in CUBES:
        fw, fh = footprint(c["size"]); u, v = c["uv"]; kind = c["kind"]
        for y in range(v, v + fh):
            for x in range(u, u + fw):
                n = random.randint(-7, 7)
                if kind == "cloth": px[x, y] = shade((108, 24, 30), n * 2) + (255,)
                elif kind == "gem": px[x, y] = shade((190, 18, 28), n) + (255,)
                else: px[x, y] = shade(IRON, n) + (255,)
        F = faces(c)
        if kind == "gem":
            for name in ("front", "back", "left", "right", "top", "bottom"):
                x0, y0, w, h = F[name]
                for yy in range(y0, y0 + h):
                    for xx in range(x0, x0 + w):
                        t = (xx - x0 + yy - y0) / max(1, w + h)
                        col = (255, 70, 70) if t < 0.25 else (235, 22, 34) if t < 0.7 else (150, 10, 20)
                        px[xx, yy] = col + (255,); gx[xx, yy] = (255, 40, 40, 40)
        elif kind == "blade":
            for name in ("front", "back"):
                crack(px, F[name], (150, 20, 22), 255, gx)
            for name in ("top", "bottom"):  # darker edges
                x0, y0, w, h = F[name]
                for yy in range(y0, y0 + h):
                    for xx in range(x0, x0 + w): px[xx, yy] = shade(IRON, -14) + (255,)
        elif kind == "grip":
            for name in ("front", "back", "left", "right"):
                x0, y0, w, h = F[name]
                for yy in range(y0 + h - 14, y0 + h):          # bottom 14 rows = wrapped grip
                    if (yy - y0) % 2 == 0:
                        for xx in range(x0, x0 + w): px[xx, yy] = (24, 22, 26, 255)
                for yy in (y0 + 6, y0 + 15, y0 + 24):          # small rivets up the pole
                    px[x0, yy] = (96, 92, 100, 255)
        elif kind == "cloth":
            for name in ("front", "back"):
                x0, y0, w, h = F[name]
                for yy in range(y0 + h - 3, y0 + h):           # ragged hem
                    for xx in range(x0, x0 + w):
                        if random.random() < 0.45: px[xx, yy] = (0, 0, 0, 0)
    tex.save(RP / "textures/entity/gravebind.png")
    glow.save(RP / "textures/entity/gravebind_emissive.png")

    wave = Image.new("RGBA", (32, 32), (0, 0, 0, 0)); wp = wave.load()
    for y in range(0, 20):
        for x in range(0, 16):
            wp[x, y] = (shade((200, 24, 24), random.randint(-25, 25)) + (255,)) if y % 4 < 3 else (20, 6, 8, 255)
    wave.save(RP / "textures/entity/grave_wave.png")

def make_item_icon():
    def draw(pulse):
        im = Image.new("RGBA", (96, 96), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        iron, dark, rim = (50, 48, 54, 255), (24, 22, 26, 255), (88, 84, 94, 255)
        red = (min(255, 150 + pulse), 24, 26, 255)
        d.rectangle([44, 30, 49, 92], fill=iron)                               # shaft
        for y in range(66, 92, 3): d.line([(44, y), (49, y)], fill=dark)       # grip wrap
        d.rectangle([42, 90, 51, 95], fill=rim)                                # pommel
        d.polygon([(38, 14), (56, 14), (56, 34), (38, 34)], fill=iron, outline=rim)   # head
        d.polygon([(56, 14), (74, 14), (86, 22), (92, 38), (94, 52), (82, 40), (70, 31), (56, 31)], fill=iron, outline=rim)  # blade
        d.polygon([(38, 16), (26, 18), (14, 28), (6, 40), (22, 30), (38, 31)], fill=iron, outline=rim)  # spike
        d.rectangle([43, 18, 50, 30], fill=red, outline=(255, 120, 120, 255))  # gem
        for pts in ([(58, 18), (66, 22), (72, 28)], [(76, 26), (84, 34), (88, 44)], [(18, 30), (28, 24)]):
            d.line(pts, fill=red, width=1)                                     # cracks
        d.polygon([(40, 36), (36, 52), (40, 62), (44, 40)], fill=(110, 24, 30, 255))   # cloth
        d.polygon([(46, 38), (50, 56), (48, 66), (46, 44)], fill=(86, 18, 24, 255))
        im = im.rotate(-32, resample=Image.NEAREST, expand=True)
        bbox = im.getbbox(); im = im.crop(bbox)
        s = min(60 / im.width, 60 / im.height)
        im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.NEAREST)
        out = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        out.paste(im, ((64 - im.width) // 2, (64 - im.height) // 2), im)
        return out
    sheet = Image.new("RGBA", (64, 64 * 6), (0, 0, 0, 0))
    for f in range(6):
        sheet.paste(draw(int(100 * (0.5 + 0.5 * math.sin(f / 6 * 2 * math.pi)))), (0, 64 * f))
    sheet.save(RP / "textures/items/gravebind.png")
    dump(RP / "textures/item_texture.json", {
        "resource_pack_name": "gravebind", "texture_name": "atlas.items",
        "texture_data": {"gravebind": {"textures": "textures/items/gravebind"}}})
    dump(RP / "textures/flipbook_textures.json", [{
        "flipbook_texture": "textures/items/gravebind", "atlas_tile": "gravebind",
        "ticks_per_frame": 4, "frames": [0, 1, 2, 3, 4, 5], "blend_frames": False}])

def make_particle_textures():
    yy, xx = np.mgrid[0:16, 0:16]
    r = np.sqrt((xx - 7.5) ** 2 + (yy - 7.5) ** 2) / 8.0
    a = np.clip(1 - r, 0, 1) ** 1.5
    a = np.clip(a + np.random.uniform(-0.06, 0.06, a.shape) * (a > 0.05), 0, 1)
    g = np.full((16, 16), 255, np.uint8)
    Image.fromarray(np.dstack([g, g, g, (a * 255).astype(np.uint8)]), "RGBA").save(RP / "textures/particle/dark.png")
    s = np.zeros((16, 16)); s[7:9, 1:15] = 1; s[1:15, 7:9] = 1
    for i in range(3, 13): s[i, i] = 0.7; s[i, 15 - i] = 0.7
    s = np.array(Image.fromarray((s * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)))
    Image.fromarray(np.dstack([g, g, g, s]), "RGBA").save(RP / "textures/particle/spark.png")

# =============================================================== ANIMATIONS (values from the spec)
def ease(t): return t * t * (3 - 2 * t)
def seg(a, b, t0, t1, eased, steps=6):
    n = steps if eased else 1
    return [(t0 + (t1 - t0) * i / n, [a[j] + (b[j] - a[j]) * (ease(i / n) if eased else i / n) for j in range(3)]) for i in range(1, n + 1)]
def track(start, segments):
    pts, cur, t = [(0, start)], start, 0
    for tick, val, eased in segments:
        pts += seg(cur, val, t, tick, eased); cur, t = val, tick
    return {f"{tk/20:.3f}": [round(x, 3) for x in v] for tk, v in pts}

# Tunable poses (attachable, bound to the hand bone). Spec: idle root rot [-38,14,-22], pos [0,-0.35,-0.28] blocks.
TP_IDLE_ROT, TP_IDLE_POS = [-38, 14, -22], [0, -5.6, -4.5]
FP_IDLE_ROT, FP_IDLE_POS = [-8, 0, -12], [0, 0, 0]

def build_animations():
    dump(RP / "animations/gravebind.animation.json", {"format_version": "1.8.0", "animations": {
        "animation.gravebind.idle": {"loop": True, "animation_length": 4.0, "bones": {
            "root": {"rotation": TP_IDLE_ROT, "position": TP_IDLE_POS},
            "blade_base": {"rotation": [0, 0, 6]},
            "cloth": {"rotation": [0, 0, "Math.sin(query.anim_time * 90) * 4"]},
            "blade_tip": {"rotation": [0, 0, "Math.sin(query.anim_time * 70) * 2"]}}},
        "animation.gravebind.idle_fp": {"loop": True, "animation_length": 4.0, "bones": {
            "root": {"rotation": FP_IDLE_ROT, "position": [FP_IDLE_POS[0], "Math.sin(query.anim_time * 120) * 0.24 + " + str(FP_IDLE_POS[1]), FP_IDLE_POS[2]]},
            "cloth": {"rotation": [0, 0, "Math.sin(query.anim_time * 90) * 3"]}}},
        "animation.gravebind.charge_fp": {"loop": True, "animation_length": 1.0, "bones": {
            "root": {"position": ["Math.sin(query.anim_time * 1800) * 0.3", "1.5 + Math.sin(query.anim_time * 2200) * 0.3", 0]}}},
        "animation.gravebind.tick": {"loop": False, "animation_length": 0.9}}})

    windup = {
        "rightarm": track([0, 0, 0], [(18, [-90, 0, -10], True), (24, [-118, 0, -14], False), (30, [-118, 0, -14], False)]),
        "leftarm": track([-30, 0, 18], [(18, [-46, 0, 23], True), (24, [-52, 0, 26], False), (30, [-52, 0, 26], False)]),
        "body": track([0, 0, 0], [(18, [-8, -11, 0], True), (24, [-9, -12, 0], False), (30, [-9, -12, 0], False)]),
        "rightleg": track([0, 0, 0], [(18, [-12, 0, 0], True), (24, [-14, 0, 0], False), (30, [-14, 0, 0], False)]),
        "leftleg": track([0, 0, 0], [(18, [12, 0, 0], True), (24, [14, 0, 0], False), (30, [14, 0, 0], False)]),
        "head": track([0, 0, 0], [(18, [-5, 5, 0], True), (24, [-6, 6, 0], False), (30, [-6, 6, 0], False)])}
    slam = {
        "rightarm": track([-118, 0, -14], [(5, [-8, 0, 6], True), (6, [14, 0, 10], False), (12, [6, 0, 8], False)]),
        "body": track([-9, -12, 0], [(6, [16, 14, 0], True), (12, [10, 10, 0], False)]),
        "rightleg": track([-14, 0, 0], [(6, [22, 0, 0], True), (12, [22, 0, 0], False)]),
        "leftleg": track([14, 0, 0], [(6, [-22, 0, 0], True), (12, [-22, 0, 0], False)])}
    end = {"rightarm": [6, 0, 8], "body": [10, 10, 0], "rightleg": [22, 0, 0], "leftleg": [-22, 0, 0]}
    recover = {b: track(v, [(20, [0, 0, 0], True)]) for b, v in end.items()}
    wrap = lambda d: {b: {"rotation": t} for b, t in d.items()}
    dump(RP / "animations/player_gravebind.animation.json", {"format_version": "1.8.0", "animations": {
        "animation.player.gravebind_idle": {"loop": True, "animation_length": 1.0,
            "bones": {"rightarm": {"rotation": [18, 0, 14]}, "body": {"rotation": [0, 4, 0]}}},
        "animation.player.gravebind_windup": {"animation_length": 1.5, "loop": "hold_on_last_frame", "bones": wrap(windup)},
        "animation.player.gravebind_slam": {"animation_length": 0.6, "loop": "hold_on_last_frame", "bones": wrap(slam)},
        "animation.player.gravebind_recover": {"animation_length": 1.0, "bones": wrap(recover)}}})
    dump(RP / "animations/grave_wave.animation.json", {"format_version": "1.8.0", "animations": {
        "animation.grave_wave.trail": {"loop": False, "animation_length": 1.0, "particle_effects": {"0.0": {"effect": "trail"}}}}})

def build_controller():
    # Particle effects fire once when a state is entered, so idle/charging each alternate between
    # two identical states every 0.9s (the 'tick' animation) to keep the smoke continuous.
    def state(nxt_self, charging):
        anims = [{"idle": "!c.is_first_person"}, {"idle_fp": "c.is_first_person"}, "tick"]
        fx = [{"effect": "smoke", "locator": "blade_tip"}]
        if charging:
            anims.append({"charge_fp": "c.is_first_person"})
            fx.insert(0, {"effect": "charge", "locator": "blade_tip"})
        trans = [{nxt_self: "query.any_animation_finished"}]
        trans.insert(0, {"idle_a": "!query.is_using_item"} if charging else {"charging_a": "query.is_using_item"})
        return {"animations": anims, "particle_effects": fx, "blend_transition": 0.2, "transitions": trans}
    dump(RP / "animation_controllers/gravebind.controller.json", {"format_version": "1.10.0", "animation_controllers": {
        "controller.animation.gravebind": {"initial_state": "idle_a", "states": {
            "idle_a": state("idle_b", False), "idle_b": state("idle_a", False),
            "charging_a": state("charging_b", True), "charging_b": state("charging_a", True)}}}})
    dump(RP / "animation_controllers/player_gravebind.controller.json", {"format_version": "1.10.0", "animation_controllers": {
        "controller.animation.player.gravebind": {"initial_state": "hold", "states": {
            "hold": {"animations": ["gravebind_idle"], "blend_transition": 0.25, "transitions": [{"windup": "query.is_using_item"}]},
            "windup": {"animations": ["gravebind_windup"], "blend_transition": 0.2, "transitions": [
                {"slam": "query.main_hand_item_use_duration >= 1.2"}, {"recover": "!query.is_using_item"}]},
            "slam": {"animations": ["gravebind_slam"], "blend_transition": 0.05, "transitions": [
                {"recover": "!query.is_using_item"}]},
            "recover": {"animations": ["gravebind_recover"], "blend_transition": 0.2, "transitions": [
                {"hold": "query.all_animations_finished"}, {"windup": "query.is_using_item"}]}}}}})

def build_render_and_attachable():
    dump(RP / "render_controllers/gravebind.render.json", {"format_version": "1.10.0", "render_controllers": {
        "controller.render.gravebind": {"geometry": "Geometry.default",
            "materials": [{"*": "variable.is_enchanted ? Material.enchanted : Material.default"}],
            "textures": ["Texture.default", "Texture.enchanted"]},
        "controller.render.gravebind_glow": {"geometry": "Geometry.glow",
            "materials": [{"*": "Material.emissive"}], "textures": ["Texture.emissive"]},
        "controller.render.grave_wave": {"geometry": "Geometry.default",
            "materials": [{"*": "Material.default"}], "textures": ["Texture.default"]}}})
    dump(RP / "attachables/gravebind.attachable.json", {"format_version": "1.10.0", "minecraft:attachable": {"description": {
        "identifier": "grave:gravebind",
        "materials": {"default": "entity_alphatest", "enchanted": "entity_alphatest_glint", "emissive": "entity_emissive_alpha"},
        "textures": {"default": "textures/entity/gravebind", "enchanted": "textures/misc/enchanted_item_glint",
                     "emissive": "textures/entity/gravebind_emissive"},
        "geometry": {"default": "geometry.gravebind", "glow": "geometry.gravebind_glow"},
        "animations": {"idle": "animation.gravebind.idle", "idle_fp": "animation.gravebind.idle_fp",
                       "charge_fp": "animation.gravebind.charge_fp", "tick": "animation.gravebind.tick",
                       "ctrl": "controller.animation.gravebind"},
        "scripts": {"animate": ["ctrl"]},
        "render_controllers": ["controller.render.gravebind", "controller.render.gravebind_glow"],
        "particle_effects": {"smoke": "grave:dark_smoke", "charge": "grave:dark_charge"}}}})
    dump(RP / "entity/grave_wave.entity.json", {"format_version": "1.10.0", "minecraft:client_entity": {"description": {
        "identifier": "grave:grave_wave",
        "materials": {"default": "entity_alphatest"},
        "textures": {"default": "textures/entity/grave_wave"},
        "geometry": {"default": "geometry.grave_wave"},
        "animations": {"trail": "animation.grave_wave.trail"},
        "scripts": {"animate": ["trail"]},
        "particle_effects": {"trail": "grave:dark_trail"},
        "render_controllers": ["controller.render.grave_wave"]}}})

# =============================================================== SOUNDS
def ff(out, graph, dur):
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-filter_complex", graph, "-map", "[o]", "-t", str(dur),
                    "-c:a", "libvorbis", "-q:a", "4", str(out)], check=True)

def build_sounds():
    S = RP / "sounds/grave"
    ff(S / "charge.ogg", "anoisesrc=d=1.5:c=brown:a=0.6,lowpass=f=260[n];sine=f=55:d=1.5[s];[n][s]amix=inputs=2:duration=first:weights=2 1,afade=t=in:d=0.25,afade=t=out:st=1.25:d=0.25[o]", 1.5)
    ff(S / "release.ogg", "anoisesrc=d=0.6:c=white:a=0.5,highpass=f=900,lowpass=f=6000,afade=t=in:d=0.08,afade=t=out:st=0.15:d=0.45[o]", 0.6)
    ff(S / "hit.ogg", "sine=f=70:d=0.5[s];anoisesrc=d=0.5:c=brown:a=0.8,lowpass=f=900[n];[s][n]amix=inputs=2:duration=first,afade=t=out:st=0.02:d=0.48,aecho=0.8:0.6:60|120:0.4|0.25[o]", 0.5)
    ff(S / "hum.ogg", "sine=f=110:d=2[a];sine=f=113:d=2[b];[a][b]amix=inputs=2,lowpass=f=400,afade=t=in:d=0.5,afade=t=out:st=1.5:d=0.5,volume=0.6[o]", 2)
    dump(RP / "sounds/sound_definitions.json", {"format_version": "1.14.0", "sound_definitions": {
        "grave.scythe.charge": {"category": "player", "max_distance": 32, "sounds": [{"name": "sounds/grave/charge", "volume": 1.0}]},
        "grave.scythe.release": {"category": "player", "max_distance": 48, "sounds": [{"name": "sounds/grave/release", "volume": 1.0}]},
        "grave.scythe.hit": {"category": "player", "max_distance": 48, "sounds": [{"name": "sounds/grave/hit", "volume": 1.0}]},
        "grave.scythe.hum": {"category": "player", "max_distance": 16, "sounds": [{"name": "sounds/grave/hum", "volume": 1.0}]}}})

if __name__ == "__main__":
    for d in ("textures/entity", "textures/items", "textures/particle"): (RP / d).mkdir(parents=True, exist_ok=True)
    build_geometry(); make_entity_textures(); make_item_icon(); make_particle_textures()
    build_animations(); build_controller(); build_render_and_attachable(); build_sounds()
    boxes = []
    for c in CUBES:
        fw, fh = footprint(c["size"]); boxes.append((c["name"], (c["uv"][0], c["uv"][1], c["uv"][0] + fw, c["uv"][1] + fh)))
    for i, (n1, a) in enumerate(boxes):
        for n2, b in boxes[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (n1, n2)
    print("assets generated; %d cubes, UV regions disjoint" % len(CUBES))
