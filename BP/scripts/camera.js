import { system } from "@minecraft/server";

// player.id -> array of run handles, so everything can be cancelled together.
const handles = new Map();

function track(player, id) {
  const list = handles.get(player.id) ?? [];
  list.push(id);
  handles.set(player.id, list);
}

function at(player, delayTicks, fn) {
  const id = system.runTimeout(() => {
    if (!player.isValid) return;
    try {
      fn();
    } catch (e) {}
  }, delayTicks);
  track(player, id);
}

function cmd(player, c) {
  try {
    player.runCommand(c);
  } catch (e) {}
}

function fade(player, inS, holdS, outS, r, g, b) {
  try {
    player.camera.fade({
      fadeColor: { red: r, green: g, blue: b },
      fadeTime: { fadeInTime: inS, holdTime: holdS, fadeOutTime: outS },
    });
  } catch (e) {}
}

// Runs while the player holds the charge: low rumble + a slow dark vignette.
export function playCharge(player) {
  cancelCinematic(player);
  cmd(player, "camerashake add @s 0.05 1.4 positional");
  at(player, 0, () => fade(player, 0.6, 0.6, 0.3, 0.1, 0, 0));
  at(player, 18, () => cmd(player, "camerashake add @s 0.12 0.7 positional"));
  at(player, 26, () => cmd(player, "camera @s fov_set 66 0.2 in_out_sine"));
}

// Runs at the moment the wave is released.
export function playImpact(player) {
  cancelCinematic(player);
  cmd(player, "camerashake add @s 0.5 0.5 positional");
  fade(player, 0.05, 0.05, 0.35, 0.35, 0.0, 0.0);
  cmd(player, "camera @s fov_set 62 0.05 out_quad");
  at(player, 4, () => cmd(player, "camerashake add @s 0.25 0.4 rotational"));
  at(player, 8, () => cmd(player, "camera @s fov_clear 0.25 in_out_sine"));
  at(player, 12, () => cmd(player, "camera @s clear"));
}

export function cancelCinematic(player) {
  const list = handles.get(player.id);
  if (list) for (const id of list) system.clearRun(id);
  handles.delete(player.id);
}

export function resetCamera(player) {
  cancelCinematic(player);
  if (!player.isValid) return;
  cmd(player, "camerashake stop @s");
  cmd(player, "camera @s fov_clear");
  cmd(player, "camera @s clear");
}

// For playerLeave, where the Player object is already gone: only drop timers.
export function dropHandles(playerId) {
  const list = handles.get(playerId);
  if (list) for (const id of list) system.clearRun(id);
  handles.delete(playerId);
}
