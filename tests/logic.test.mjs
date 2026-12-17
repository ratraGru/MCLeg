// Runs the script modules against a tiny mock of @minecraft/server.
import { register } from "node:module";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import os from "node:os";

// Build a temp copy of BP/scripts with the module import redirected to a mock.
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "gb-"));
const src = path.resolve("BP/scripts");
for (const f of fs.readdirSync(src)) {
  fs.writeFileSync(path.join(tmp, f), fs.readFileSync(path.join(src, f), "utf8").replace('"@minecraft/server"', '"./mock.js"').replace(/from "\.\/([a-z_]+)"/g, 'from "./$1.js"'));
}
fs.writeFileSync(path.join(tmp, "package.json"), '{"type":"module"}');
fs.writeFileSync(path.join(tmp, "mock.js"), `
let tick = 0; const timers = new Map(); let nid = 1;
export const state = { sub: {}, players: [], now: Date.now() };
const sig = (n) => ({ subscribe: (cb) => { (state.sub[n] ??= []).push(cb); return cb; } });
export const world = {
  beforeEvents: { itemUse: sig("b.itemUse") },
  afterEvents: { itemStartUse: sig("itemStartUse"), itemCompleteUse: sig("itemCompleteUse"), itemReleaseUse: sig("itemReleaseUse"),
    itemStopUse: sig("itemStopUse"), playerSpawn: sig("playerSpawn"), entityDie: sig("entityDie"), playerLeave: sig("playerLeave") },
  getAllPlayers: () => state.players, getEntity: () => undefined };
export const system = {
  get currentTick() { return tick; },
  runTimeout(fn, d) { const id = nid++; timers.set(id, { at: tick + d, fn }); return id; },
  runInterval(fn, d) { const id = nid++; timers.set(id, { at: tick + d, fn, every: d }); return id; },
  run(fn) { return this.runTimeout(fn, 0); },
  clearRun(id) { timers.delete(id); },
  advance(n) { for (let i = 0; i < n; i++) { tick++; for (const [id, t] of [...timers]) { if (t.at <= tick && timers.has(id)) { if (t.every) t.at += t.every; else timers.delete(id); t.fn(); } } } },
  pending() { return timers.size; } };
`);
const mock = await import(path.join(tmp, "mock.js"));

let nowOffset = 0; const realNow = Date.now; Date.now = () => realNow() + nowOffset;

function makePlayer(id) {
  const props = new Map(); const cmds = []; const cds = []; const sounds = []; const fades = [];
  const dimension = { entities: [], playSound: (s) => sounds.push(s), spawnParticle() {},
    spawnEntity: (t, loc) => { const e = makeEntity(t, loc, dimension); dimension.entities.push(e); return e; },
    getEntities: ({ location, maxDistance }) => dimension.entities.filter(e => e.isValid && Math.hypot(e.location.x-location.x, e.location.y-location.y, e.location.z-location.z) <= maxDistance) };
  const p = { id, typeId: "minecraft:player", isValid: true, location: { x: 0, y: 0, z: 0 }, dimension,
    getDynamicProperty: (k) => props.get(k), setDynamicProperty: (k, v) => v === undefined ? props.delete(k) : props.set(k, v),
    startItemCooldown: (c, t) => cds.push([c, t]), runCommand: (c) => cmds.push(c),
    camera: { fade: (o) => fades.push(o), clear() {} },
    getViewDirection: () => ({ x: 0, y: 0, z: 1 }), getHeadLocation: () => ({ x: 0, y: 1.6, z: 0 }),
    getComponent: (c) => c === "minecraft:health" ? {} : undefined, applyDamage() {}, applyKnockback() {},
    _cmds: cmds, _cds: cds, _sounds: sounds, _fades: fades, _props: props };
  dimension.entities.push(p);
  return p;
}
function makeEntity(typeId, loc, dim, hp = true) {
  const e = { id: "e" + Math.random(), typeId, location: { ...loc }, dimension: dim, isValid: true, dmg: [], kb: [],
    getComponent: (c) => c === "minecraft:health" && hp ? {} : c === "minecraft:projectile" ? { shoot: (v) => { e.vel = v; } } : undefined,
    applyDamage: (a, o) => e.dmg.push([a, o.damagingEntity?.id]), applyKnockback: (h, v) => e.kb.push([h, v]),
    remove: () => { e.isValid = false; }, applyImpulse() {} };
  return e;
}
const fire = (n, ev) => (mock.state.sub[n] ?? []).forEach(cb => cb(ev));
await import(path.join(tmp, "main.js"));
const stack = { typeId: "grave:gravebind" };

// 1. Full charge: complete event -> wave + damage rules
const p = makePlayer("p1");
const zombie = makeEntity("minecraft:zombie", { x: 0, y: 1, z: 6 }, p.dimension);
const crowd = makeEntity("minecraft:zombie", { x: 4, y: 1, z: 6 }, p.dimension);
const far = makeEntity("minecraft:zombie", { x: 30, y: 1, z: 6 }, p.dimension);
p.dimension.entities.push(zombie, crowd, far);
fire("itemStartUse", { source: p, itemStack: stack });
assert(p._cmds.some(c => c.startsWith("camerashake")), "charge shake");
fire("itemCompleteUse", { source: p, itemStack: stack });
fire("itemReleaseUse", { source: p, itemStack: stack, useDuration: 0 }); // same tick: must not double fire
const waves = p.dimension.entities.filter(e => e.typeId === "grave:grave_wave");
assert.equal(waves.length, 1, "exactly one wave (complete+release deduped)");
assert(waves[0].vel && waves[0].vel.z > 0, "wave shot forward");
assert.equal(p._cds.length, 1, "native cooldown bar started once");
assert.equal(p._cds[0][1], 1200, "60s = 1200 ticks");
// move wave onto the zombie and tick
waves[0].location = { x: 0, y: 1.6, z: 5.5 };
mock.system.advance(2);
assert.deepEqual(zombie.dmg.map(d => d[0]), [36], "direct hit = 36 once");
assert.deepEqual(crowd.dmg.map(d => d[0]), [12], "splash = 12 once");
assert.equal(far.dmg.length, 0, "out of radius untouched");
assert.equal(p.dmg, undefined);
mock.system.advance(30);
assert.deepEqual(zombie.dmg.length, 1, "no repeat hits over lifetime");
assert(!waves[0].isValid, "wave removed after lifetime");
// owner never damaged: dist 0 from wave at spawn
// 2. Cooldown blocks re-fire, persists, relog restores
fire("itemStartUse", { source: p, itemStack: stack });
fire("itemCompleteUse", { source: p, itemStack: stack });
mock.system.advance(1);
assert.equal(p.dimension.entities.filter(e => e.typeId === "grave:grave_wave").length, 1, "no 2nd wave during cooldown");
let cancelled = false; fire("b.itemUse", { source: p, itemStack: stack, set cancel(v) { cancelled = v; } });
assert(cancelled, "beforeEvent cancels use on cooldown");
// 3. relog: new player object, same props, 30s later
nowOffset += 30000;
const p2 = makePlayer("p1"); p2._props.set("grave:cd", p._props.get("grave:cd"));
fire("playerSpawn", { player: p2, initialSpawn: true }); mock.system.advance(25);
assert.equal(p2._cds.length, 1); assert(p2._cds[0][1] > 550 && p2._cds[0][1] <= 600, "remaining ~30s restored: " + p2._cds[0][1]);
// expired value counts as done
nowOffset += 40000; const p3 = makePlayer("p1"); p3._props.set("grave:cd", p._props.get("grave:cd"));
fire("playerSpawn", { player: p3, initialSpawn: true }); mock.system.advance(25);
assert.equal(p3._cds.length, 0); assert.equal(p3._props.size, 0, "expired value dropped");
// 4. early release cancels, no wave
const p4 = makePlayer("p4");
fire("itemStartUse", { source: p4, itemStack: stack });
fire("itemReleaseUse", { source: p4, itemStack: stack, useDuration: 20 });
fire("itemStopUse", { source: p4, itemStack: stack }); mock.system.advance(3);
assert.equal(p4.dimension.entities.filter(e => e.typeId === "grave:grave_wave").length, 0, "early release: no wave");
assert(p4._cmds.includes("camera @s clear"), "camera reset after cancel");
// 5. death / leave leave nothing pending
const p5 = makePlayer("p5");
fire("itemStartUse", { source: p5, itemStack: stack });
fire("entityDie", { deadEntity: p5 });
const p6 = makePlayer("p6"); fire("itemStartUse", { source: p6, itemStack: stack });
fire("playerLeave", { playerId: "p6" });
mock.system.advance(60);
assert(!p6._cmds.some(c => c.includes("fov_set 66")), "leave cancelled pending camera timers");
console.log("logic tests: all passed");
