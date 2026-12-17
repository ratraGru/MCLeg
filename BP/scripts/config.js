// Single place for every tunable number. Text never lives here (see RP/texts).
export const ITEM_ID = "grave:gravebind";
export const WAVE_ID = "grave:grave_wave";
export const COOLDOWN_CATEGORY = "gravebind_ulti";
export const COOLDOWN_MS = 60000;
export const COOLDOWN_PROP = "grave:cd";

export const CHARGE_TICKS = 30; // hold time for the ulti (1.5s). Item use_duration is huge on purpose.

export const WAVE_SPEED = 1.2; // blocks per tick
export const WAVE_LIFETIME_TICKS = 20;
export const DIRECT_RADIUS = 1.8;
export const SPLASH_RADIUS = 7;
export const DIRECT_DAMAGE = 36; // 24 impact + 12 splash, as in the PRD
export const SPLASH_DAMAGE = 12;
export const KNOCKBACK_H = 0.8;
export const KNOCKBACK_V = 0.5;

export const HUM_INTERVAL_TICKS = 40;
export const HUM_VOLUME = 0.35;

// Chat diagnostics ([GB] ...). Toggle in game with: /scriptevent gravebind:debug
export const DEBUG_DEFAULT = true;
