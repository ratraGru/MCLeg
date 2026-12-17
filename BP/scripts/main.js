import { world, system } from "@minecraft/server";
import * as cd from "./cooldown_guard";
import * as cam from "./camera";
import { launchWave, stopWavesOf } from "./wave";
import {
  ITEM_ID, CHARGE_TICKS, HUM_INTERVAL_TICKS, HUM_VOLUME, DEBUG_DEFAULT, COOLDOWN_CATEGORY,
} from "./config";

const isGravebind = (stack) => stack !== undefined && stack.typeId === ITEM_ID;
const charging = new Map(); // player id -> { startTick, timer, fired }
const debugOff = new Set();
let debugDefault = DEBUG_DEFAULT;

function dbg(player, msg) {
  const on = debugDefault ? !debugOff.has(player.id) : debugOff.has(player.id);
  if (!on) return;
  try { player.sendMessage("[GB] " + msg); } catch (e) {}
}

function holdingGravebind(player) {
  try {
    return isGravebind(player.getComponent("minecraft:equippable")?.getEquipment("Mainhand"));
  } catch (e) { return false; }
}

function fire(player, reason) {
  if (cd.isOnCooldown(player)) {
    dbg(player, "cooldown " + Math.ceil(cd.remainingMs(player) / 1000) + "s");
    cam.resetCamera(player);
    return false;
  }
  cd.startCooldown(player);
  cam.playImpact(player);
  try { player.dimension.playSound("grave.scythe.release", player.location); } catch (e) {}
  launchWave(player);
  dbg(player, "FIRE (" + reason + ")");
  return true;
}

function endCharge(playerId) {
  const st = charging.get(playerId);
  if (st && st.timer !== undefined) system.clearRun(st.timer);
  charging.delete(playerId);
  return st;
}

// Block a new charge while on cooldown.
world.beforeEvents.itemUse.subscribe((ev) => {
  if (isGravebind(ev.itemStack) && cd.isOnCooldown(ev.source)) {
    ev.cancel = true;
  }
});

world.afterEvents.itemUse.subscribe((ev) => {
  if (isGravebind(ev.itemStack)) dbg(ev.source, "itemUse");
});

world.afterEvents.itemStartUse.subscribe((ev) => {
  const p = ev.source;
  if (!isGravebind(ev.itemStack)) return;
  dbg(p, "start use");
  if (cd.isOnCooldown(p)) return;
  endCharge(p.id);
  const st = { startTick: system.currentTick, fired: false, timer: undefined };
  charging.set(p.id, st);
  cam.playCharge(p);
  try { p.dimension.playSound("grave.scythe.charge", p.location); } catch (e) {}
  // Auto-fire when the hold reaches 1.5s, as long as the scythe is still in hand.
  st.timer = system.runTimeout(() => {
    st.timer = undefined;
    if (!p.isValid || charging.get(p.id) !== st) return;
    if (!holdingGravebind(p)) { endCharge(p.id); cam.resetCamera(p); return; }
    st.fired = true;
    fire(p, "hold " + CHARGE_TICKS + " ticks");
  }, CHARGE_TICKS);
});

world.afterEvents.itemStopUse.subscribe((ev) => {
  const p = ev.source;
  if (!isGravebind(ev.itemStack)) return;
  const st = charging.get(p.id);
  const held = st ? system.currentTick - st.startTick : -1;
  dbg(p, "stop use, held " + held + " ticks" + (st && st.fired ? " (already fired)" : ""));
  if (!st) return;
  endCharge(p.id);
  if (!st.fired) {
    if (held >= CHARGE_TICKS) fire(p, "release late"); // timer missed
    else cam.resetCamera(p); // released early: cancel, no cooldown spent
  }
});

world.afterEvents.playerSpawn.subscribe((ev) => {
  cd.restoreOnSpawn(ev.player);
  if (!ev.initialSpawn) cam.resetCamera(ev.player); // respawn after death
});

world.afterEvents.entityDie.subscribe((ev) => {
  const e = ev.deadEntity;
  if (e.typeId !== "minecraft:player") return;
  endCharge(e.id);
  stopWavesOf(e.id);
  cam.resetCamera(e);
});

world.afterEvents.playerLeave.subscribe((ev) => {
  endCharge(ev.playerId);
  stopWavesOf(ev.playerId);
  cam.dropHandles(ev.playerId);
});

// One shared interval for the ambient hum (not one per player).
system.runInterval(() => {
  for (const p of world.getAllPlayers()) {
    if (holdingGravebind(p)) {
      try { p.dimension.playSound("grave.scythe.hum", p.location, { volume: HUM_VOLUME }); } catch (e) {}
    }
  }
}, HUM_INTERVAL_TICKS);

// ---- Test helpers (work without holding the item, so each part can be checked alone) ----
//   /scriptevent gravebind:debug    toggle [GB] chat diagnostics
//   /scriptevent gravebind:fire     fire the wave right now (tests wave, damage, particles, camera)
//   /scriptevent gravebind:reset    clear cooldown and camera
//   /scriptevent gravebind:status   print cooldown / held item
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  if (!ev.id.startsWith("gravebind:")) return;
  const p = ev.sourceEntity;
  if (!p || p.typeId !== "minecraft:player") return;
  const cmd = ev.id.slice("gravebind:".length);
  if (cmd === "debug") {
    if (debugOff.has(p.id)) debugOff.delete(p.id); else debugOff.add(p.id);
    p.sendMessage("[GB] debug toggled");
  } else if (cmd === "fire") {
    fire(p, "scriptevent");
  } else if (cmd === "reset") {
    cd.clearCooldown(p);
    cam.resetCamera(p);
    p.sendMessage("[GB] cooldown and camera reset");
  } else if (cmd === "status") {
    p.sendMessage("[GB] scripts running. holding=" + holdingGravebind(p) +
      " cooldownLeft=" + Math.ceil(cd.remainingMs(p) / 1000) + "s category=" + COOLDOWN_CATEGORY);
  }
});

