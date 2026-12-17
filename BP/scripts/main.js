import { world, system } from "@minecraft/server";
import * as cd from "./cooldown_guard";
import * as cam from "./camera";
import { launchWave, stopWavesOf } from "./wave";
import {
  ITEM_ID, CHARGE_TICKS, RELEASE_SLACK_TICKS, HUM_INTERVAL_TICKS, HUM_VOLUME,
} from "./config";

const isGravebind = (stack) => stack !== undefined && stack.typeId === ITEM_ID;
const charging = new Set(); // player ids currently charging
const lastFire = new Map(); // player id -> tick of last fire (dedupe complete/release)

function fire(player) {
  if (lastFire.get(player.id) === system.currentTick) return;
  lastFire.set(player.id, system.currentTick);
  charging.delete(player.id);
  if (cd.isOnCooldown(player)) {
    cam.resetCamera(player);
    return;
  }
  cd.startCooldown(player);
  cam.playImpact(player);
  try { player.dimension.playSound("grave.scythe.release", player.location); } catch (e) {}
  launchWave(player);
}

// Block a new charge while on cooldown (native cooldown also blocks it).
world.beforeEvents.itemUse.subscribe((ev) => {
  if (isGravebind(ev.itemStack) && cd.isOnCooldown(ev.source)) ev.cancel = true;
});

world.afterEvents.itemStartUse.subscribe((ev) => {
  const p = ev.source;
  if (!isGravebind(ev.itemStack) || cd.isOnCooldown(p)) return;
  charging.add(p.id);
  cam.playCharge(p);
  try { p.dimension.playSound("grave.scythe.charge", p.location); } catch (e) {}
});

// Fully held: the engine completes the use at 1.5s.
world.afterEvents.itemCompleteUse.subscribe((ev) => {
  if (isGravebind(ev.itemStack) && charging.has(ev.source.id)) fire(ev.source);
});

// Released right at the end of the charge also counts; early release cancels.
world.afterEvents.itemReleaseUse.subscribe((ev) => {
  const p = ev.source;
  if (!isGravebind(ev.itemStack) || !charging.has(p.id)) return;
  if (ev.useDuration <= RELEASE_SLACK_TICKS) fire(p);
});

world.afterEvents.itemStopUse.subscribe((ev) => {
  const p = ev.source;
  if (!isGravebind(ev.itemStack) || !charging.has(p.id)) return;
  // Next tick: if a fire event came right behind this one, keep the camera.
  system.run(() => {
    if (lastFire.get(p.id) === undefined || system.currentTick - lastFire.get(p.id) > 2) {
      charging.delete(p.id);
      if (p.isValid) cam.resetCamera(p);
    }
  });
});

world.afterEvents.playerSpawn.subscribe((ev) => {
  cd.restoreOnSpawn(ev.player);
  if (!ev.initialSpawn) cam.resetCamera(ev.player); // respawn after death
});

world.afterEvents.entityDie.subscribe((ev) => {
  const e = ev.deadEntity;
  if (e.typeId !== "minecraft:player") return;
  charging.delete(e.id);
  stopWavesOf(e.id);
  cam.resetCamera(e);
});

world.afterEvents.playerLeave.subscribe((ev) => {
  charging.delete(ev.playerId);
  lastFire.delete(ev.playerId);
  stopWavesOf(ev.playerId);
  cam.dropHandles(ev.playerId);
});

// One shared interval for the ambient hum (not one per player).
system.runInterval(() => {
  for (const p of world.getAllPlayers()) {
    const held = p.getComponent("minecraft:equippable")?.getEquipment("Mainhand");
    if (isGravebind(held)) {
      try { p.dimension.playSound("grave.scythe.hum", p.location, { volume: HUM_VOLUME }); } catch (e) {}
    }
  }
}, HUM_INTERVAL_TICKS);
