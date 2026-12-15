"""
spline.py : Modul A: Closed Catmull-Rom spline + kontrol kecepatan (px/s, arc-length, ease).

Label sumber kode:
  [P7]      diambil dari materi dosen p7_catmull_rom.py
  [P7*]     berbasis P7 dengan modifikasi (perubahannya dijelaskan di komentar)
  [GROUP]   kode dari kelompok
  [CLAUDE]  ditulis oleh Claude

Jalankan mandiri:  python spline.py
Kontrol : atas/W = lebih cepat | bawah/S = lebih lambat | E = ease-in/out on/off
          M = mode arc-length / t seragam | geser titik kunci dengan mouse | space = pause

Penggunaan ke modul lain:
    from spline import Path, make_initial_keys
    path = Path(make_initial_keys())
    pos = path.update(dt)      # posisi ujung tongkat
    path.speed                 # laju terukur (px/s)
    path.speed_norm            # laju ternormalisasi 0..1 (untuk modul partikel)
"""
import numpy as np
import pyray as rl

# Config
SCREEN_W, SCREEN_H = 1280, 720
CAULDRON_X, CAULDRON_Y = 640, 450              # [GROUP] modul particle

# Area cairan cauldron
AREA_CENTER = np.array([CAULDRON_X, CAULDRON_Y - 120], float)   # [GROUP] pusat permukaan ramuan
AREA_RADII = np.array([155.0, 30.0])                            # [GROUP] radius horizontal & vertikal

PATH_RX, PATH_RY = 110, 20     # ukuran jalur awal
KEY_LIMIT = 0.90               # titik kunci dijepit ke dalam 90% elips cairan
CURVE_LIMIT = 0.97             # seluruh kurva harus di dalam 97% elips cairan
NUM_KEYS = 6                   # jumlah key point

SPEED_START = 75.0             # px/s, kecepatan awal
SPEED_MAX = 250.0              # px/s, batas atas (juga pembagi untuk speed_norm)
SPEED_STEP = 25.0              # px/s per sekali tekan tombol
ACCEL = 320.0                  # px/s^2, batas perubahan laju (tidak ada sentakan)

# Warna kuali:
DARK_COLOR = rl.Color(45, 50, 66, 255)
BODY_COLOR = rl.Color(92, 102, 121, 255)
RIM_COLOR = rl.Color(101, 110, 130, 255)
POTION_EDGE = rl.Color(42, 143, 105, 255)
POTION_COLOR = rl.Color(103, 220, 153, 255)

# [P7] Matriks basis: p(u) = [u^3 u^2 u 1] . MCR . [P0 P1 P2 P3]^T, segmen P1 ke P2, u dalam [0, 1]
MCR = 0.5 * np.array([[-1.0,  3.0, -3.0,  1.0],
                      [ 2.0, -5.0,  4.0, -1.0],
                      [-1.0,  0.0,  1.0,  0.0],
                      [ 0.0,  2.0,  0.0,  0.0]])

# [P7] catmull_rom (sama persis)
def catmull_rom(P0, P1, P2, P3, u):
    T = np.array([u**3, u**2, u, 1.0])
    return T @ MCR @ np.array([P0, P1, P2, P3])

# [P7*] dari tambah_titik_hantu. P7 membuat titik hantu di kedua ujung (kurva terbuka).
# Di sini jalur tertutup: tetangga sebelum K[0] adalah K[-1], sesudah K[-1] adalah K[0] dan K[1].
def add_closing_points(K):
    K = np.asarray(K, dtype=float)
    return np.vstack([K[-1], K, K[0], K[1]])

# [P7] dari titik_jalur (hanya diganti nama)
def path_point(Kp, t):
    """t dalam [0, jumlah_segmen]; bagian bulat = nomor segmen, sisanya = u lokal."""
    nseg = len(Kp) - 3
    i = min(int(t), nseg - 1)
    return catmull_rom(Kp[i], Kp[i + 1], Kp[i + 2], Kp[i + 3], t - i)

# [P7*] dari fungsi bangun_tabel. Perubahan: sampel per segmen 60 -> 40 (tabel dibangun ulang saat  titik digeser),
# ikut mengembalikan titik sampel (untuk menggambar dan uji area), dan  panjang total dijaga agar tidak nol.
def build_table(Kp, samples_per_segment=40):
    """Aproksimasi arc length dengan jumlah panjang segmen garis kecil."""
    nseg = len(Kp) - 3
    ts = np.linspace(0.0, nseg, nseg * samples_per_segment + 1)
    pts = np.array([path_point(Kp, t) for t in ts])
    seg_len = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg_len)])
    total = max(s[-1], 1e-9)
    return ts, s / total, total, pts       # s dinormalisasi ke [0, 1]


# [P7] dari fungsi t_dari_s
def t_from_s(ts, s_norm, s_target):
    """Invers tabel: cari parameter t yang jaraknya tepat s_target."""
    return float(np.interp(s_target, s_norm, ts))


# [P7] dari fungsi ease_sinus
def ease_sine(t):
    return (np.sin(t * np.pi - np.pi / 2.0) + 1.0) / 2.0

# -- Stirring constraint
# [CLAUDE]
def clamp_to_area(p, limit):
    """Jepit titik ke dalam elips cairan (dikecilkan sebesar limit) secara radial."""
    q = (np.asarray(p, float) - AREA_CENTER) / AREA_RADII
    d = np.linalg.norm(q)
    if d > limit:
        q = q * (limit / d)
    return AREA_CENTER + q * AREA_RADII


# [CLAUDE]
def inside_area(points, limit):
    """True untuk setiap titik yang berada di dalam elips cairan (dikecilkan sebesar limit)."""
    q = (points - AREA_CENTER) / AREA_RADII
    return np.sum(q * q, axis=1) <= limit * limit


# [CLAUDE]
def make_initial_keys():
    """6 titik kunci awal pada elips di tengah permukaan ramuan."""
    a = np.arange(NUM_KEYS) * (2 * np.pi / NUM_KEYS)
    return AREA_CENTER + np.stack([PATH_RX * np.cos(a), PATH_RY * np.sin(a)], axis=1)


# [CLAUDE] struktur kelas. Isi update() berasal dari main() P7 dengan tambahan kontrol kecepatan
class Path:
    def __init__(self, keys):
        self.use_arc_length = True       
        self.use_ease = False      
        self.paused = False      
        # phase maju sebesar jarak / panjang jalur, sehingga laju dalam px/s.
        self.phase = 0.0                 # posisi dalam satu putaran, 0..1
        self.speed_target = SPEED_START  # laju yang dipilih pengguna (px/s)
        self.speed_cmd = SPEED_START     # laju yang sudah dihaluskan dan dipakai (px/s)
        self.speed = 0.0                 # laju terukur ujung tongkat (px/s)
        self.speed_norm = 0.0            # laju terukur / SPEED_MAX, dijepit 0..1
        self._apply(np.array(keys, float), *self._compute(keys))
        self.pos = path_point(self.Kp, 0.0)

    @staticmethod
    def _compute(keys):
        Kp = add_closing_points(keys)
        return (Kp,) + build_table(Kp)

    def _apply(self, keys, Kp, ts, s_norm, length, pts):
        self.keys, self.Kp, self.ts = keys, Kp, ts
        self.s_norm, self.length, self.pts = s_norm, length, pts
        self.nseg = len(Kp) - 3

    def faster(self):                    # [CLAUDE]
        self.speed_target = min(SPEED_MAX, self.speed_target + SPEED_STEP)

    def slower(self):                    # [CLAUDE]
        self.speed_target = max(0.0, self.speed_target - SPEED_STEP)

    def move_key(self, i, target):
        """Geser titik kunci i ke target. Titik dijepit ke area cairan; bila kurva yang
        terbentuk keluar dari area, perubahan ditolak (return False)."""
        keys = self.keys.copy()
        keys[i] = clamp_to_area(target, KEY_LIMIT)
        result = self._compute(keys)
        if not np.all(inside_area(result[4], CURVE_LIMIT)):
            return False
        self._apply(keys, *result)       # [P7*] tabel dibangun ulang saat titik kunci berubah
        return True
    
    def toggle_pause(self):
        self.paused = not self.paused

    def update(self, dt):
        if self.paused:
            return self.pos
        # [CLAUDE] laju didekatkan ke target dengan percepatan terbatas
        max_dv = ACCEL * dt
        self.speed_cmd += float(np.clip(self.speed_target - self.speed_cmd, -max_dv, max_dv))
        # [CLAUDE] jarak yang ditempuh dt ini (speed_cmd * dt) dibagi panjang jalur -> kemajuan fase
        self.phase = (self.phase + self.speed_cmd * dt / self.length) % 1.0
        # [P7*] dari main() P7: (ease) -> jarak ternormalisasi -> parameter t -> posisi
        s = ease_sine(self.phase) if self.use_ease else self.phase
        t = t_from_s(self.ts, self.s_norm, s) if self.use_arc_length else s * self.nseg
        new_pos = path_point(self.Kp, t)
        # [CLAUDE] laju terukur dari perpindahan posisi per dt
        self.speed = float(np.linalg.norm(new_pos - self.pos) / dt) if dt > 0 else 0.0
        self.speed_norm = min(self.speed / SPEED_MAX, 1.0)
        self.pos = new_pos
        return new_pos


# -- Gambar Kuali
def V(p):                                # [P7]
    return rl.Vector2(float(p[0]), float(p[1]))


# [GROUP] potongan draw cauldron dari kelompok modul particle
def draw_cauldron(x, y):
    # Legs
    rl.draw_rectangle(x - 145, y + 100, 35, 44, DARK_COLOR)
    rl.draw_rectangle(x + 110, y + 100, 35, 44, DARK_COLOR)
    # Pot body and shading
    rl.draw_ellipse(x, y + 5, 180, 135, DARK_COLOR)
    rl.draw_ellipse(x, y - 12, 180, 125, BODY_COLOR)
    # Rim
    rl.draw_ellipse(x, y - 110, 180, 48, DARK_COLOR)
    rl.draw_ellipse(x, y - 120, 180, 48, RIM_COLOR)
    # Potion surface
    rl.draw_ellipse(x, y - 120, 166, 36, POTION_EDGE)
    rl.draw_ellipse(x, y - 120, 155, 30, POTION_COLOR)


# [CLAUDE]
def draw_dashed_ellipse(center, rx, ry, color, n=72):
    """Garis elips putus-putus: gambar segmen selang-seling."""
    a = np.linspace(0.0, 2 * np.pi, n + 1)
    pts = center + np.stack([rx * np.cos(a), ry * np.sin(a)], axis=1)
    for i in range(0, n, 2):
        rl.draw_line_ex(V(pts[i]), V(pts[i + 1]), 2, color)

# -- Standalone Testing
# [P7*] kerangka loop, input drag mouse, dan penanda jarak sama dari main() P7; sisanya [CLAUDE]
def main():
    path = Path(make_initial_keys())
    dragged, rejected = -1, False

    rl.init_window(SCREEN_W, SCREEN_H, "Modul A: Catmull-Rom & Kontrol Kecepatan")
    rl.set_target_fps(60)
    while not rl.window_should_close():
        dt = min(rl.get_frame_time(), 0.05)
        if rl.is_key_pressed(rl.KEY_M): path.use_arc_length = not path.use_arc_length
        if rl.is_key_pressed(rl.KEY_E): path.use_ease = not path.use_ease
        if rl.is_key_pressed(rl.KEY_UP): path.faster()
        if rl.is_key_pressed(rl.KEY_DOWN): path.slower()
        
        if rl.is_key_pressed(rl.KEY_SPACE): path.toggle_pause()

        mp = rl.get_mouse_position()
        mouse = np.array([mp.x, mp.y])
        if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            dist = np.linalg.norm(path.keys - mouse, axis=1)
            if dist.min() < 14:
                dragged = int(dist.argmin())
        if rl.is_mouse_button_released(rl.MOUSE_BUTTON_LEFT):
            dragged, rejected = -1, False
        if dragged >= 0:
            rejected = not path.move_key(dragged, mouse)

        path.update(dt)

        rl.begin_drawing()
        rl.clear_background(rl.Color(22, 25, 43, 255))
        draw_cauldron(CAULDRON_X, CAULDRON_Y)
        draw_dashed_ellipse(AREA_CENTER, AREA_RADII[0] * KEY_LIMIT, AREA_RADII[1] * KEY_LIMIT,
                            rl.Color(255, 255, 255, 200))                 # batas area titik kunci
        for a, b in zip(path.pts[:-1], path.pts[1:]):
            rl.draw_line_ex(V(a), V(b), 3, rl.Color(255, 80, 100, 220))
        for i in range(10):                                               # penanda jarak sama
            q = path_point(path.Kp, t_from_s(path.ts, path.s_norm, i / 10.0))
            rl.draw_circle_v(V(q), 4, rl.LIGHTGRAY)
        for i, p in enumerate(path.keys):
            col = rl.RED if (i == dragged and rejected) else rl.ORANGE
            rl.draw_circle_v(V(p), 7, col)
            rl.draw_text(f"K{i}", int(p[0]) + 10, int(p[1]) - 24, 18, rl.RAYWHITE)
        rl.draw_circle_v(V(path.pos), 9, rl.YELLOW)
        rl.draw_fps(20, 20)
        rl.draw_text(f"Mode: {'arc-length' if path.use_arc_length else 't seragam'} {'| Paused' if path.paused else ''}",
                     20, 44, 20, rl.RAYWHITE)
        rl.draw_text(f"Ease-in/out: {'ON' if path.use_ease else 'OFF'}  Panjang jalur: {path.length:.0f} px  Phase: {path.phase:.2f}",
                     20, 74, 18, rl.LIGHTGRAY)
        rl.draw_text(f"Kecepatan: target {path.speed_target:.0f} px/s | terukur {path.speed:.0f} px/s"
                     f" | norm {path.speed_norm:.2f}", 20, 100, 18, rl.LIGHTGRAY)
        rl.draw_text("atas/bawah: kecepatan | E: ease | M: ganti mode | mouse: geser titik kunci | space: pause", 20, SCREEN_H - 28, 18, rl.LIGHTGRAY)
        rl.end_drawing()
    rl.close_window()


if __name__ == "__main__":
    main()