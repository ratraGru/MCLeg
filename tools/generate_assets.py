#!/usr/bin/env python3
"""Generates every binary/derived asset (geometry, textures, animations, sounds).
Re-run after tweaking any constant. Output is committed so builds need no tools."""
import json, math, random, subprocess, os, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
RP = ROOT / "RP"
random.seed(7); np.random.seed(7)

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2) + "\n")

# ---------------------------------------------------------------- geometry
# (name, origin, size, uv). UV regions are laid out so none overlap.
CUBES = {
    "shaft":      [([-1, -14, -1], [2, 42, 2], [0, 0])],
    "blade_base": [([-9, 26.5, -0.5], [9, 3, 1], [10, 0]),
                   ([-1.5, 25.5, -1.5], [3, 3, 3], [10, 20])],      # gem at the joint
    "blade_tip":  [([-17, 24, -0.5], [8, 3, 1], [10, 6]),
                   ([-23, 21.5, -0.5], [6, 2, 1], [10, 12])],
    "cloth":      [([1, 2, -0.5], [3, 10, 1], [34, 0]),
                   ([-4, 5, -0.5], [3, 10, 1], [44, 0]),
                   ([1, -8, -0.5], [3, 10, 1], [54, 0])],
}
def box_footprint(size, uv):
    w, h, d = size
    return (uv[0], uv[1], uv[0] + 2*(d+w), uv[1] + d + h)

def build_geometry():
    def cube(o, s, uv): return {"origin": o, "size": s, "uv": uv}
    bones = [
        {"name": "root", "pivot": [0, 0, 0]},
        {"name": "shaft", "parent": "root", "pivot": [0, 28, 0],
         "cubes": [cube(*c) for c in CUBES["shaft"]]},
        {"name": "blade_base", "parent": "root", "pivot": [0, 28, 0],
         "cubes": [cube(*c) for c in CUBES["blade_base"]]},
        {"name": "blade_tip", "parent": "blade_base", "pivot": [-9, 28, 0],
         "cubes": [cube(*c) for c in CUBES["blade_tip"]],
         "locators": {"blade_tip": [-24, 22.5, 0]}},
        {"name": "cloth", "parent": "root", "pivot": [0, 10, 0],
         "cubes": [cube(*c) for c in CUBES["cloth"]]},
    ]
    dump(RP / "models/attachables/gravebind.geo.json", {
        "format_version": "1.12.0",
        "minecraft:geometry": [{
            "description": {"identifier": "geometry.gravebind",
                            "texture_width": 64, "texture_height": 64,
                            "visible_bounds_width": 4, "visible_bounds_height": 4,
                            "visible_bounds_offset": [0, 1, 0]},
            "bones": bones}]})

    # wave projectile: a small dark crescent made of 3 flat boxes
    dump(RP / "models/entity/grave_wave.geo.json", {
        "format_version": "1.12.0",
        "minecraft:geometry": [{
            "description": {"identifier": "geometry.grave_wave",
                            "texture_width": 16, "texture_height": 16,
                            "visible_bounds_width": 3, "visible_bounds_height": 3,
                            "visible_bounds_offset": [0, 0, 0]},
            "bones": [{"name": "body", "pivot": [0, 0, 0], "cubes": [
                {"origin": [-6, -1, -0.5], "size": [12, 2, 1], "uv": [0, 0]},
                {"origin": [-9, -3, -0.5], "size": [4, 2, 1], "uv": [0, 4]},
                {"origin": [5, -3, -0.5], "size": [4, 2, 1], "uv": [0, 8]}]}]}]})

# ---------------------------------------------------------------- textures
def noise_fill(img, box, base, spread):
    x0, y0, x1, y1 = [int(v) for v in box]
    px = img.load()
    for y in range(y0, min(y1, img.height)):
        for x in range(x0, min(x1, img.width)):
            n = random.randint(-spread, spread)
            px[x, y] = tuple(max(0, min(255, c + n)) for c in base) + (255,)

def make_entity_texture():
    tex = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    # Alpha rule for entity_emissive_alpha: opaque = normal, lower alpha = glow.
    GLOW_A = 70
    for name, cubes in CUBES.items():
        for o, s, uv in cubes:
            box = box_footprint(s, uv)
            if name == "cloth":
                noise_fill(tex, box, (96, 18, 22), 14)
            elif name == "shaft":
                noise_fill(tex, box, (22, 20, 24), 8)
            else:
                noise_fill(tex, box, (14, 14, 18), 8)
    d = ImageDraw.Draw(tex)
    px = tex.load()
    # red cracks on the blade faces (glow) - front/back strips of each blade cube
    for o, s, uv in CUBES["blade_base"][:1] + CUBES["blade_tip"]:
        x0, y0, x1, y1 = box_footprint(s, uv)
        for _ in range(int(s[0] * 0.9)):
            x = random.randint(int(x0), int(x1) - 1)
            y = random.randint(int(y0) + 1, int(y1) - 1)
            r, g, b, _a = px[x, y]
            px[x, y] = (255, 40, 30, GLOW_A)
            if x + 1 < x1: px[x + 1, y] = (230, 30, 25, GLOW_A)
    gx0, gy0, gx1, gy1 = box_footprint([3, 3, 3], [10, 20])
    for y in range(int(gy0), int(gy1)):
        for x in range(int(gx0), int(gx1)):
            px[x, y] = (255, 30, 30, 45)
    # darker edge of shaft
    (RP / "textures/entity").mkdir(parents=True, exist_ok=True)
    tex.save(RP / "textures/entity/gravebind.png")

    wave = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    noise_fill(wave, (0, 0, 16, 12), (180, 20, 20), 20)
    wave.save(RP / "textures/entity/grave_wave.png")

def make_item_icon():
    """6 vertical frames of 64x64 -> 64x384 (PRD said 384x64, which is horizontal)."""
    frames = []
    for f in range(6):
        im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.line([(14, 58), (46, 8)], fill=(28, 26, 30, 255), width=5)      # shaft
        d.line([(14, 58), (46, 8)], fill=(60, 56, 64, 255), width=1)
        d.arc([10, 0, 58, 34], 200, 345, fill=(20, 20, 26, 255), width=6)   # blade
        pulse = 150 + int(100 * (0.5 + 0.5 * math.sin(f / 6 * 2 * math.pi)))
        d.arc([10, 0, 58, 34], 215, 335, fill=(pulse, 20, 20, 255), width=1)  # crack
        d.ellipse([42, 4, 50, 12], fill=(pulse, 20, 20, 255))                # gem
        d.line([(22, 40), (14, 52)], fill=(110, 20, 28, 255), width=3)      # cloth
        frames.append(im)
    sheet = Image.new("RGBA", (64, 64 * 6), (0, 0, 0, 0))
    for i, im in enumerate(frames): sheet.paste(im, (0, 64 * i))
    (RP / "textures/items").mkdir(parents=True, exist_ok=True)
    sheet.save(RP / "textures/items/gravebind.png")
    dump(RP / "textures/item_texture.json", {
        "resource_pack_name": "gravebind", "texture_name": "atlas.items",
        "texture_data": {"gravebind": {"textures": "textures/items/gravebind"}}})
    dump(RP / "textures/flipbook_textures.json", [{
        "flipbook_texture": "textures/items/gravebind", "atlas_tile": "gravebind",
        "ticks_per_frame": 4, "frames": [0, 1, 2, 3, 4, 5], "blend_frames": False}])

def make_particle_textures():
    (RP / "textures/particle").mkdir(parents=True, exist_ok=True)
    yy, xx = np.mgrid[0:16, 0:16]
    r = np.sqrt((xx - 7.5) ** 2 + (yy - 7.5) ** 2) / 8.0
    a = np.clip(1 - r, 0, 1) ** 1.5
    a = np.clip(a + np.random.uniform(-0.06, 0.06, a.shape) * (a > 0.05), 0, 1)
    g = np.full((16, 16), 255, np.uint8)
    Image.fromarray(np.dstack([g, g, g, (a * 255).astype(np.uint8)]), "RGBA").save(
        RP / "textures/particle/dark.png")
    s = np.zeros((16, 16))
    s[7:9, 1:15] = 1; s[1:15, 7:9] = 1
    for i in range(3, 13): s[i, i] = 0.7; s[i, 15 - i] = 0.7
    s = np.array(Image.fromarray((s * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)))
    Image.fromarray(np.dstack([g, g, g, s]), "RGBA").save(RP / "textures/particle/spark.png")

# ---------------------------------------------------------------- animations
def ease(t):  # smoothstep
    return t * t * (3 - 2 * t)

def keys(points, ticks_ease=None, steps=6):
    """points: list of (tick, [x,y,z]). Segments flagged eased get extra keyframes."""
    out = {}
    for i, (t, v) in enumerate(points):
        out[f"{t/20:.4f}".rstrip("0").rstrip(".") or "0"] = v
    return out

def seg(a, b, t0, t1, eased, steps=6):
    res = []
    n = steps if eased else 1
    for i in range(1, n + 1):
        u = i / n
        k = ease(u) if eased else u
        res.append((t0 + (t1 - t0) * u, [a[j] + (b[j] - a[j]) * k for j in range(3)]))
    return res

def track(start, segments):
    pts = [(0, start)]
    cur, t = start, 0
    for (tick, val, eased) in segments:
        pts += seg(cur, val, t, tick, eased)
        cur, t = val, tick
    d = {}
    for tick, v in pts:
        d[f"{tick/20:.3f}"] = [round(x, 3) for x in v]
    return d

def build_animations():
    # attachable (animates the scythe model itself)
    loop = 4.0  # 80 ticks
    n = 16
    cloth = {f"{loop*i/n:.3f}": [0, 0, f"Math.sin({360*i/n}) * 4"] for i in range(n)}
    dump(RP / "animations/gravebind.animation.json", {
        "format_version": "1.8.0",
        "animations": {
            "animation.gravebind.idle": {
                "loop": True, "animation_length": 4.0,
                "bones": {
                    "root": {"rotation": [-38, 14, -22], "position": [0, -5.6, -4.5]},
                    "blade_base": {"rotation": [0, 0, 6]},
                    "cloth": {"rotation": [0, 0, "Math.sin(query.anim_time * 90) * 4"]},
                    "blade_tip": {"rotation": [0, 0, "Math.sin(query.anim_time * 70) * 2"]}}},
            "animation.gravebind.idle_fp": {
                "loop": True, "animation_length": 4.0,
                "bones": {
                    "root": {"rotation": [-8, 0, -12],
                             "position": [0, "Math.sin(query.anim_time * 120) * 0.24", 0]},
                    "cloth": {"rotation": [0, 0, "Math.sin(query.anim_time * 90) * 3"]}}}}})

    # player animations (body bones). Values straight from the PRD; tune in game.
    windup = {
        "rightarm": track([0, 0, 0], [(18, [-90, 0, -10], True), (24, [-118, 0, -14], False), (30, [-118, 0, -14], False)]),
        "leftarm":  track([-30, 0, 18], [(18, [-46, 0, 23], True), (24, [-52, 0, 26], False), (30, [-52, 0, 26], False)]),
        "body":     track([0, 0, 0], [(18, [-8, -11, 0], True), (24, [-9, -12, 0], False), (30, [-9, -12, 0], False)]),
        "rightleg": track([0, 0, 0], [(18, [-12, 0, 0], True), (24, [-14, 0, 0], False), (30, [-14, 0, 0], False)]),
        "leftleg":  track([0, 0, 0], [(18, [12, 0, 0], True), (24, [14, 0, 0], False), (30, [14, 0, 0], False)]),
        "head":     track([0, 0, 0], [(18, [-5, 5, 0], True), (24, [-6, 6, 0], False), (30, [-6, 6, 0], False)]),
    }
    slam = {
        "rightarm": track([-118, 0, -14], [(5, [-8, 0, 6], True), (6, [14, 0, 10], False), (12, [6, 0, 8], False)]),
        "body":     track([-9, -12, 0], [(6, [16, 14, 0], True), (12, [10, 10, 0], False)]),
        "rightleg": track([-14, 0, 0], [(6, [22, 0, 0], True), (12, [22, 0, 0], False)]),
        "leftleg":  track([14, 0, 0], [(6, [-22, 0, 0], True), (12, [-22, 0, 0], False)]),
    }
    slam_end = {"rightarm": [6, 0, 8], "body": [10, 10, 0], "rightleg": [22, 0, 0], "leftleg": [-22, 0, 0]}
    recover = {b: track(v, [(20, [0, 0, 0], True)]) for b, v in slam_end.items()}
    idle = {
        "rightarm": {"rotation": [18, 0, 14]},
        "body": {"rotation": [0, 4, 0]}}
    def bones(d): return {b: {"rotation": r} if isinstance(r, dict) is False else r for b, r in d.items()}
    def wrap(d): return {b: {"rotation": t} for b, t in d.items()}
    dump(RP / "animations/player_gravebind.animation.json", {
        "format_version": "1.8.0",
        "animations": {
            "animation.player.gravebind_idle": {"loop": True, "animation_length": 1.0, "bones": idle},
            "animation.player.gravebind_windup": {"animation_length": 1.5, "loop": "hold_on_last_frame", "bones": wrap(windup)},
            "animation.player.gravebind_slam": {"animation_length": 0.6, "loop": "hold_on_last_frame", "bones": wrap(slam)},
            "animation.player.gravebind_recover": {"animation_length": 1.0, "bones": wrap(recover)}}})

# ---------------------------------------------------------------- sounds
def ff(out, expr, dur):
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + expr + ["-t", str(dur), "-c:a", "libvorbis", "-q:a", "4", str(out)]
    subprocess.run(cmd, check=True)

def build_sounds():
    S = RP / "sounds/grave"
    ff(S / "charge.ogg", ["-filter_complex",
        "anoisesrc=d=1.5:c=brown:a=0.6,lowpass=f=260[n];sine=f=55:d=1.5[s];[n][s]amix=inputs=2:duration=first:weights=2 1,afade=t=in:d=0.25,afade=t=out:st=1.25:d=0.25[o]",
        "-map", "[o]"], 1.5)
    ff(S / "release.ogg", ["-filter_complex",
        "anoisesrc=d=0.6:c=white:a=0.5,highpass=f=900,lowpass=f=6000,afade=t=in:d=0.08,afade=t=out:st=0.15:d=0.45[o]",
        "-map", "[o]"], 0.6)
    ff(S / "hit.ogg", ["-filter_complex",
        "sine=f=70:d=0.5[s];anoisesrc=d=0.5:c=brown:a=0.8,lowpass=f=900[n];[s][n]amix=inputs=2:duration=first,afade=t=out:st=0.02:d=0.48,aecho=0.8:0.6:60|120:0.4|0.25[o]",
        "-map", "[o]"], 0.5)
    ff(S / "hum.ogg", ["-filter_complex",
        "sine=f=110:d=2[a];sine=f=113:d=2[b];[a][b]amix=inputs=2,lowpass=f=400,afade=t=in:d=0.5,afade=t=out:st=1.5:d=0.5,volume=0.6[o]",
        "-map", "[o]"], 2)
    dump(RP / "sounds/sound_definitions.json", {
        "format_version": "1.14.0",
        "sound_definitions": {
            "grave.scythe.charge":  {"category": "player", "max_distance": 32, "sounds": [{"name": "sounds/grave/charge", "volume": 1.0}]},
            "grave.scythe.release": {"category": "player", "max_distance": 48, "sounds": [{"name": "sounds/grave/release", "volume": 1.0}]},
            "grave.scythe.hit":     {"category": "player", "max_distance": 48, "sounds": [{"name": "sounds/grave/hit", "volume": 1.0}]},
            "grave.scythe.hum":     {"category": "player", "max_distance": 16, "sounds": [{"name": "sounds/grave/hum", "volume": 1.0}]}}})

if __name__ == "__main__":
    build_geometry(); make_entity_texture(); make_item_icon(); make_particle_textures()
    build_animations(); build_sounds()
    # sanity: no overlapping UV footprints
    boxes = [(n, box_footprint(s, uv)) for n, cs in CUBES.items() for o, s, uv in cs]
    for i, (n1, a) in enumerate(boxes):
        for n2, b in boxes[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (n1, n2, a, b)
    print("assets generated; UV regions disjoint")
