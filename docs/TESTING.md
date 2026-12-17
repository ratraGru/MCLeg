# Panduan tes dan tuning (Gravebind v2, desain dari PDF)

## Penyebab bug v1 dan perbaikannya
| Gejala | Penyebab | Perbaikan |
|---|---|---|
| Sabit tidak muncul saat dipegang | Bone `root` attachable tidak punya `"binding": "q.item_slot_to_bone_name(c.item_slot)"` (vanilla trident memakainya). Tanpa ini model tidak menempel ke tangan | Binding ditambahkan ke `root` di kedua geometry |
| Tidak ada efek skill | `minecraft:use_modifiers` saja tidak membuat item bisa ditahan (dokumentasi: harus bersama food/shooter/throwable). Event charge tidak pernah terpicu | Ditambah `minecraft:food` (nutrition 0, can_always_eat) + `use_duration` 3600 s ala busur, jadi tidak pernah selesai dan tidak pernah habis. Script mengukur tahan 1.5 s sendiri dan menembak otomatis |
| Cooldown | Komponen cooldown native bisa terpicu saat tombol ditekan | Durasi native 0.05 s hanya untuk mendeklarasikan kategori bar UI; 60 detik asli diset script saat tembakan keluar |

## Urutan tes (dari paling dasar)
1. `/give @s grave:gravebind`, lalu pegang. Sabit harus terlihat (third person: F5). Kalau tidak terlihat: kirim saya screenshot + isi Content Log (Settings > Creator > Content Log).
2. `/scriptevent gravebind:status` harus membalas `[GB] scripts running...`. Kalau diam, script tidak jalan (cek BP aktif dan Beta APIs tidak diperlukan).
3. `/scriptevent gravebind:fire` menembak gelombang tanpa perlu memegang item. Ini memisahkan masalah: kalau ini jalan tapi tahan klik kanan tidak, masalahnya di mekanik "use" item.
4. Tahan klik kanan. Chat harus menampilkan `[GB] start use`, lalu setelah 1.5 s `[GB] FIRE (hold 30 ticks)`. Lepas lebih awal: `[GB] stop use, held N ticks` dan tidak ada cooldown terpakai.
5. `/scriptevent gravebind:reset` menghapus cooldown dan kamera. `/scriptevent gravebind:debug` mematikan/menyalakan pesan [GB].

## Yang masih tebakan (setel di `tools/generate_assets.py`, lalu push; Actions yang membangun ulang)
- `TP_IDLE_ROT`, `TP_IDLE_POS`: pose sabit di belakang badan (third person).
- `FP_IDLE_ROT`, `FP_IDLE_POS`: posisi first person.
- Rotasi lengan windup/slam (`build_animations`): tanda +/- bisa terbalik.
- `GLOW_INFLATE` dan alpha glow (70): kalau retakan tidak menyala atau seluruh bilah jadi hitam, bilang saja, saya ganti ke satu pass.

## Jawaban untuk 7 titik ambigu di PDF (bagian 4)
1. Flipbook: 64x384 vertikal.
2. `grave_wave`: model 3D bulan sabit energi (5 kotak melengkung) + partikel trail.
3. `dark_burst`: 28 partikel (script yang memicu, nilai 12 di entity sudah dihapus).
4. Poros: kotak 2x2 biasa (Bedrock tidak punya prisma heksagonal).
5. Idle `rightarm`: ada `animation.player.gravebind_idle`.
6. Kain: tidak ikut glow (gelap).
7. FOV kick: tepat saat gelombang keluar (`playImpact`), bukan 1.5 s sesudahnya. Fase charge punya rumble + vignette sendiri.
