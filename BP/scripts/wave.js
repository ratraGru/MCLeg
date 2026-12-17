import { system, world } from "@minecraft/server";
import {
  WAVE_ID, WAVE_SPEED, WAVE_LIFETIME_TICKS, DIRECT_RADIUS, SPLASH_RADIUS,
  DIRECT_DAMAGE, SPLASH_DAMAGE, KNOCKBACK_H, KNOCKBACK_V,
} from "./config";

// Core damage logic. Done here (not with area_attack) because area_attack
// cannot exclude the owner and would hit the caster.
const active = new Map(); // waveId -> {runId, ownerId}

function dist2(a, b) {
  const dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z;
  return dx * dx + dy * dy + dz * dz;
}

function damageable(entity) {
  if (!entity.isValid) return false;
  if (entity.typeId === WAVE_ID) return false;
  return entity.getComponent("minecraft:health") !== undefined;
}

function hurt(target, amount, owner, dir) {
  try {
    target.applyDamage(amount, { cause: "entityAttack", damagingEntity: owner });
    target.applyKnockback({ x: dir.x * KNOCKBACK_H, z: dir.z * KNOCKBACK_H }, KNOCKBACK_V);
  } catch (e) {}
}

export function launchWave(owner) {
  const dir = owner.getViewDirection();
  const head = owner.getHeadLocation();
  const start = { x: head.x + dir.x, y: head.y - 0.3 + dir.y, z: head.z + dir.z };
  const wave = owner.dimension.spawnEntity(WAVE_ID, start);
  const proj = wave.getComponent("minecraft:projectile");
  const velocity = { x: dir.x * WAVE_SPEED, y: dir.y * WAVE_SPEED, z: dir.z * WAVE_SPEED };
  if (proj) proj.shoot(velocity, { uncertainty: 0 });
  else wave.applyImpulse(velocity);

  const flat = Math.hypot(dir.x, dir.z) || 1;
  const kdir = { x: dir.x / flat, z: dir.z / flat };
  const direct = new Set();
  const splashed = new Set();
  let age = 0;

  const runId = system.runInterval(() => {
    age++;
    if (!wave.isValid || age > WAVE_LIFETIME_TICKS) return stop(wave);
    const loc = wave.location;
    const dim = wave.dimension;
    const near = dim.getEntities({ location: loc, maxDistance: SPLASH_RADIUS });
    for (const e of near) {
      if (e.id === owner.id || !damageable(e) || direct.has(e.id)) continue;
      const hitDirect = dist2(e.location, loc) <= DIRECT_RADIUS * DIRECT_RADIUS;
      if (hitDirect) {
        direct.add(e.id);
        splashed.add(e.id);
        hurt(e, DIRECT_DAMAGE, owner, kdir);
        try { dim.spawnParticle("grave:dark_burst", e.location); } catch (x) {}
        try { dim.playSound("grave.scythe.hit", e.location); } catch (x) {}
      } else if (!splashed.has(e.id)) {
        splashed.add(e.id);
        hurt(e, SPLASH_DAMAGE, owner, kdir);
      }
    }
  }, 1);
  active.set(wave.id, { runId, ownerId: owner.id });
}

function stop(wave) {
  const rec = active.get(wave.id);
  if (rec) system.clearRun(rec.runId);
  active.delete(wave.id);
  try { if (wave.isValid) wave.remove(); } catch (e) {}
}

export function stopWavesOf(ownerId) {
  for (const [wid, rec] of active) {
    if (rec.ownerId !== ownerId) continue;
    system.clearRun(rec.runId);
    active.delete(wid);
    const e = world.getEntity(wid);
    try { if (e && e.isValid) e.remove(); } catch (x) {}
  }
}
