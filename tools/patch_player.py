#!/usr/bin/env python3
"""Builds RP/entity/player.entity.json from the vanilla file in tools/vanilla.

Player bones can only be animated from the player's own client entity, never from
an attachable, so the PRD's "player animations inside the attachable" cannot work.
Re-run this (with a fresh vanilla copy) after a Minecraft update."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
src = ROOT / "tools/vanilla/player.entity.json"
dst = ROOT / "RP/entity/player.entity.json"
d = json.loads(src.read_text())
desc = d["minecraft:client_entity"]["description"]
desc["animations"].update({
    "gravebind_ctrl": "controller.animation.player.gravebind",
    "gravebind_idle": "animation.player.gravebind_idle",
    "gravebind_windup": "animation.player.gravebind_windup",
    "gravebind_slam": "animation.player.gravebind_slam",
    "gravebind_recover": "animation.player.gravebind_recover",
})
cond = "!variable.is_first_person && query.is_item_name_any('slot.weapon.mainhand', 'grave:gravebind')"
entry = {"gravebind_ctrl": cond}
animate = desc["scripts"]["animate"]
if entry not in animate:
    animate.append(entry)  # last, so it overrides the vanilla arm poses
dst.write_text(json.dumps(d, indent=2) + "\n")
print("wrote", dst)
