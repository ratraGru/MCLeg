# Koreksi PRD (apa yang berbeda dari dokumen asli, dan kenapa)

Status verifikasi: struktur, referensi, UUID, JSON, logika script (mock) sudah dites otomatis.
**Belum dites di dalam game**: visual, pose, animasi, particle, dan perilaku engine (daftar di bagian C).

> Pembaruan v2: lihat juga `docs/TESTING.md`. Poin 7 dan 11 di bawah sudah direvisi: item memakai `minecraft:food` + use_duration besar (script mengukur hold 1.5 s), dan glow memakai dua pass dengan geometry glow terpisah (inflate 0.03).

## A. Salah/tidak jalan di PRD, sudah diperbaiki

| # | PRD | Masalah | Perbaikan |
|---|-----|---------|-----------|
| 1 | Sec 7/8: animasi player (windup/slam/recover) dipasang di attachable | Attachable hanya bisa menganimasikan bone miliknya sendiri, bukan lengan/badan player | Dipindah ke `RP/entity/player.entity.json` (hasil patch dari file vanilla lewat `tools/patch_player.py`), kondisi: pegang `grave:gravebind` dan bukan first person |
| 2 | Controller `controller.animation.gravebind` dipakai attachable dan player | Satu ID untuk dua fungsi, bentrok | Dipecah: `controller.animation.gravebind` (attachable) dan `controller.animation.player.gravebind` (player) |
| 3 | Sec 1.2: pose sabit di belakang hanya dari animasi attachable | Lengan player tidak ikut bergerak | Ditambah `animation.player.gravebind_idle` (lengan kanan diputar ke belakang) |
| 4 | Sec 17.2: `fade @s 0.35 0.2 0.2`, `fov @s -8`, `fov @s 70`, `camera @s clear` | Sintaks salah: tidak ada perintah `fov`; `fade` harus `/camera @s fade time ...` | Fade pakai API `player.camera.fade()`. FOV pakai `/camera @s fov_set <fov> <ease> <type>` dan `fov_clear`. Shake tetap `/camerashake add` |
| 5 | Sec 17.3: `itemStartUse -> batalkan` | `afterEvents` tidak bisa membatalkan apa pun | Pembatalan lewat `beforeEvents.itemUse` (cancel) + cooldown native item. `itemStartUse` hanya memulai efek charge |
| 6 | Sec 17.3: ulti dipicu `itemCompleteUse` saja | Untuk item non-consumable event ini tidak dijamin terpicu | Memicu dari `itemCompleteUse` ATAU `itemReleaseUse` (sisa <= 3 tick), dengan dedupe per tick |
| 7 | Sec 5: `minecraft:shooter` dengan `ammunition: []` | Item charge/shooter tanpa amunisi umumnya tidak bisa menembak sama sekali (PRD sendiri menandai ini risiko) | Shooter dan `minecraft:projectile` item dibuang. Gelombang di-spawn script dan ditembak lewat `EntityProjectileComponent.shoot()` |
| 8 | Sec 6: `area_attack` kena pemilik, dan `impact_damage` dengan `remove_on_hit:false` bisa kena berulang | PRD mengakui area_attack tidak kenal owner tapi tidak menyelesaikannya: caster akan kena 12 damage | Damage dipindah ke `BP/scripts/wave.js`: langsung 36 (sekali), splash 12 (sekali), pemilik dikecualikan, set hit per gelombang |
| 9 | Sec 6: `minecraft:pushable`, `minecraft:explode` | `pushable` sudah ditolak engine 1.26.10+ (seluruh entity ditolak diam-diam). `explode` power 0 tidak berguna | Keduanya dihapus |
| 10 | Tidak ada client entity untuk `grave:grave_wave` | Projectile tidak punya visual, dan `grave:dark_trail` tidak pernah terpasang ke mana pun | Ditambah `RP/entity/grave_wave.entity.json`, geometry, texture, animasi trail |
| 11 | Sec 10/12: pass emissive terpisah, texture emissive "hitam pekat di sisanya" | Pass kedua dengan texture hitam solid akan menimpa seluruh model jadi hitam | Satu pass, material `entity_emissive_alpha`; area glow ditandai dengan alpha rendah di texture utama (aturan dari wiki Bedrock). `gravebind_emissive.png` dan `controller.render.gravebind_glow` dihapus |
| 12 | Sec 12: icon `384x64`, "6 frame vertikal" | Kontradiktif (384x64 itu horizontal) | 64x384 vertikal, 6 frame, flipbook 4 tick/frame |
| 13 | Sec 9: posisi `[0,-0.35,-0.28]` | Posisi animasi Bedrock dalam piksel, bukan blok | Dikali 16 jadi `[0,-5.6,-4.5]` |
| 14 | Sec 17.1: `restoreOnSpawn` pakai `/item replace` | Tidak menerapkan ulang cooldown | Pakai `player.startItemCooldown(category, sisaTick)` dari sisa waktu `grave:cd` |
| 15 | Sec 4: min engine 1.21.10 | `player.entity.json` vanilla yang dipakai sebagai basis berformat 1.26.0 | min engine kedua pack jadi `[1,26,0]` |
| 16 | Sec 17.2: sinematik 1.8 detik dimulai setelah charge selesai | Build-up justru terjadi saat charge | Dipecah: `playCharge` (rumble + vignette saat tahan) dan `playImpact` (shake, flash, FOV kick saat lepas) |
| 17 | Sec 1.6/21: "Realm menonaktifkan script" | Klaim ini tidak saya verifikasi dan kemungkinan sudah usang | Core damage kini bergantung script. Kalau script mati, item tetap bisa di-give tapi tidak menembak. Silakan konfirmasi sendiri di Realm Anda |
| 18 | Sec 14: hum "tiap 40 tick" | Per-player timer boros | Satu `system.runInterval` global (bukan `setInterval`) |

## B. Keputusan yang saya ambil di luar PRD

- `BP/scripts/config.js` menampung semua angka (damage, radius, durasi). `CHARGE_TICKS` dicek validator agar sama dengan `use_duration`.
- Particle `dark_burst` dipicu script saat kena target.
- Glint pada model 3D attachable tidak dibuat (ikon item tetap berkilau via `minecraft:glint`).
- Poros 6 sisi tidak mungkin di Bedrock (hanya kotak), jadi poros 2x2 piksel.

## C. Harus dites di game (tidak bisa saya verifikasi dari sini)

1. `minecraft:cooldown` tidak langsung menyala saat tombol ditekan (kalau iya, item tidak bisa di-charge). Kalau iya: hapus komponen itu dan andalkan guard script.
2. `itemCompleteUse` terpicu pada tahan penuh 1.5 detik. Kalau tidak, jalur `itemReleaseUse` yang menangani.
3. Pose belakang tidak menembus badan (geser `position` root di `gravebind.animation.json`, atau pivot 0.15 di Z).
4. Arah rotasi lengan di `player_gravebind.animation.json` (nilai PRD, tanda +/- bisa terbalik). Semua dibangkitkan dari `tools/generate_assets.py`.
5. Glow `entity_emissive_alpha` pada attachable (wiki hanya mendokumentasikan entity). Kalau tidak menyala, naikkan/turunkan `GLOW_A`.
6. `use_animation: "spear"` di first person.
7. Pemilihan `main_hand_item_use_duration >= 1.2` sebagai pemicu slam.
8. FPS di HP mid-range saat ulti, dan uji 2 pemain di Realm.

## D. Pembuatan ulang

```
python3 tools/generate_assets.py   # geometry, texture, animasi, sound
python3 tools/patch_player.py      # player.entity.json dari vanilla
node tests/logic.test.mjs          # logika script
python3 tools/build.py             # validasi + dist/Gravebind.mcaddon
```
