import { system } from "@minecraft/server";
import { COOLDOWN_CATEGORY, COOLDOWN_MS, COOLDOWN_PROP } from "./config";

function endsAt(player) {
  const v = player.getDynamicProperty(COOLDOWN_PROP);
  return typeof v === "number" ? v : 0;
}

export function remainingMs(player) {
  return Math.max(0, endsAt(player) - Date.now());
}

export function isOnCooldown(player) {
  return remainingMs(player) > 0;
}

function applyBar(player, ms) {
  try {
    player.startItemCooldown(COOLDOWN_CATEGORY, Math.ceil(ms / 50));
  } catch (e) {
    // Player may be invalid or item cooldown unsupported; the stored value still guards.
  }
}

// Never overwrites a cooldown that is still running.
export function startCooldown(player) {
  if (isOnCooldown(player)) return;
  player.setDynamicProperty(COOLDOWN_PROP, Date.now() + COOLDOWN_MS);
  applyBar(player, COOLDOWN_MS);
}

export function clearCooldown(player) {
  player.setDynamicProperty(COOLDOWN_PROP, undefined);
  try {
    player.startItemCooldown(COOLDOWN_CATEGORY, 0);
  } catch (e) {}
}

// Re-applies the UI bar after relog. A missing/expired value counts as "done".
export function restoreOnSpawn(player) {
  const left = remainingMs(player);
  if (left <= 0) {
    player.setDynamicProperty(COOLDOWN_PROP, undefined);
    return;
  }
  // Item cooldowns can only be applied once the player is fully in the world.
  system.runTimeout(() => {
    if (player.isValid) applyBar(player, remainingMs(player));
  }, 20);
}
