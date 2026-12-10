# Modul D: Sistem Partikel

File: `particles.py`

## 1. Integrasi ke main

```python
from particles import CauldronParticles

# Inisialisasi sekali (posisi acuan cauldron)
effects = CauldronParticles(x=640, y=450)

# Update tiap frame
effects.update(dt, stir_speed, fire_intensity)

# call di dalam blok rendering sesuai sama layernya (e.g. : api paling bawah, smoke paling atas)
effects.draw_fire()
effects.draw_bubbles()
effects.draw_smoke()
```

| Input | Keterangan |
|---|---|
| `x`, `y` | Posisi acuan cauldron (px). |
| `dt` | Delta time dari main loop (detik). |
| `stir_speed` | Speed dari end effector Modul B (px/s). |
| `fire_intensity` | Intensitas api (0-1); untuk ngatur emisi api dan asap. |

Window, input user, assets, dan urutan rendering dihandle di main. Posisi emitter nanti perlu disesuain sama posisi asset cauldron. Intensitas 0 = stop emisi api dan asap baru, tapi partikel yang sudah ada tetap bergerak sampai lifetime habis.

Fungsi tambahan:

- `effects.get_stats()`: get untuk jumlah partikel (`fire_count`, `bubble_count`, `smoke_count`, `total_count`) dan emitter rate (`fire_rate`, `bubble_rate`, `smoke_rate`).
- `effects.reset()`: hapus partikel aktif dan reset carry emitter.

## 2. Parameter yang bisa diubah

Untuk konfigurasi : `CauldronParticles.__init__()` di dalam `particles.py`.

| Parameter | Pengaruh |
|---|---|
| `max_fire_rate` | Densitas api pada intensitas penuh (partikel/s). Preset: 180–3000. note: >1000 terlalu terang|
| `max_smoke_rate` | Densitas asap pada intensitas penuh (partikel/s). |
| `min_bubble_rate` | Laju emisi gelembung saat tidak ada pengadukan. |
| `max_bubble_rate` | Laju emisi gelembung maksimum. |
| `reference_stir_speed` | Kelajuan pengadukan untuk mencapai emisi gelembung maksimum (px/s). |

Konfigurasi masing-masing emitter (`self.fire`, `self.bubble`, `self.smoke`):

| Parameter | Pengaruh |
|---|---|
| `x`, `y` | Posisi pusat emitter terhadap posisi cauldron. |
| `spawn_width`, `spawn_height` | Ukuran area kemunculan partikel (spawn area) (px). |
| `vx_range`, `vy_range` | Rentang kecepatan awal horizontal dan vertikal (px/s). Nilai vertikal negatif geraknya ke atas. |
| `ax`, `ay` | Percepatan horizontal dan vertikal (px/s²). |
| `outward_velocity_factor` | Penyebaran ke samping berdasarkan posisi awal partikel. |
| `lifetime_range` | Rentang umur partikel (detik). |
| `size_range` | Rentang radius awal partikel (px). |
| `end_size_scale` | Skala radius akhir: kurang dari 1 mengecil, lebih dari 1 membesar. |
| `colors` | Palet RGBA sepanjang lifetime; alpha 0 transparan, 255 opaque. |

Contoh format `colors`:

```python
# Satu warna (komanya bukan typo)
colors = ((120, 240, 100, 180),)

# Dua warna + fading
colors = ((150, 150, 160, 150), (150, 150, 160, 0))
```

Contoh hanya untuk format palet. Pakai nilai asli di dalam `particles.py` buat acuan.

Pengaturan rendering ada di `draw_fire()`, `draw_bubbles()`, dan `draw_smoke()`: `soft=True` menghasilkan soft edge dan `BLEND_ADDITIVE` meningkatkan kecerahan partikel yang bertumpukan. Untuk sekarang yang memakai additive blend adalah api dan yang memakai soft edge adalah asap.

## 3. Pengujian standalone

```bash
python particles.py
```

| Tombol | Fungsi |
|---|---|
| Atas / Bawah | Menaikkan / menurunkan intensitas api. |
| Kiri / Kanan | Menurunkan / menaikkan kelajuan pengadukan simulasi. |
| Q / E | Menurunkan / menaikkan preset kepadatan api. |
| F | Menyalakan / mematikan api. |
| R | Reset partikel. |

Kontrol cuma berlaku untuk demo standalone. Untuk scene gabungan, input dihandle oleh main program.
