"""
main.py - Diorama "Cooking Poison": penyihir mengaduk ramuan di kuali.

Rantai interaksi:  Spline (spline.py) -> IK (kinematik.py) -> Partikel (particles.py)
  1. Path menggerakkan titik target ujung tongkat sepanjang jalur Catmull-Rom.
  2. IK (CCD) menggerakkan lengan agar tangan membawa tongkat; ujung tongkat mengikuti titik itu.
  3. Laju ujung tongkat HASIL IK (bukan laju spline) menentukan jumlah gelembung.
"""
import math

import numpy as np
import pyray as rl

from modules.spline import (
    Path,
    SPEED_START,
    AREA_RADII,
    KEY_LIMIT,
    CURVE_LIMIT,
    NUM_KEYS,
    CAULDRON_X,
    CAULDRON_Y,
    PATH_RX as SPLINE_PATH_RX,
    PATH_RY as SPLINE_PATH_RY,
    V,
    draw_dashed_ellipse,
)
from modules.kinematik import build_arm, follow_target, draw as draw_arm, identity, apply, BODY_OFFSET
from modules.particles import CauldronParticles, draw_cauldron

# ---------------------------------------------------------------------
# Config (semua posisi & skala diatur di main.py)
# ---------------------------------------------------------------------
W, H = 1280, 720
FPS = 60

BG = rl.Color(22, 25, 43, 255)
FLOOR = rl.Color(42, 39, 57, 255)
WOOD = rl.Color(145, 91, 48, 255)
GOLD = rl.Color(235, 177, 66, 255)

CAULDRON_POS = (720.0, 540.0)
CAULDRON_SCALE = 0.75

SHOULDER_POS = (430.0, 380.0)
BODY_DRAW_OFFSET = (-100.0, -200.0)      # offset tambahan relatif terhadap SHOULDER_POS + BODY_OFFSET
STICK_VEC = np.array([115.0, 55.0])      # vektor dari ujung tangan ke ujung tongkat (px)

# Jalur spline awal (dikali CAULDRON_SCALE agar proporsional dengan permukaan ramuan)
PATH_RX = SPLINE_PATH_RX * CAULDRON_SCALE
PATH_RY = SPLINE_PATH_RY * CAULDRON_SCALE

SPEED_TAU = 0.2                          # detik, konstanta waktu penghalus laju hasil IK
TRACK_WARN_PX = 2.0                      # galat pelacakan di atas ini ditandai merah
FIRE_RATE_LEVELS = (180, 300, 500, 750, 1000, 2000, 3000)


# ---------------------------------------------------------------------
# Fungsi bantu
# ---------------------------------------------------------------------
def draw_background():
    rl.draw_rectangle(0, 0, W, H, BG)
    rl.draw_rectangle(0, 620, W, 100, FLOOR)


def get_potion_center():
    """Pusat permukaan ramuan setelah posisi dan skala kuali diterapkan."""
    cx, cy = CAULDRON_POS
    return np.array([cx, cy - 120.0 * CAULDRON_SCALE], dtype=float)


def get_effective_radii():
    """Radius elips cairan yang terskala sesuai CAULDRON_SCALE."""
    return AREA_RADII * CAULDRON_SCALE


def make_keys(rx, ry):
    """Titik kunci awal pada elips di tengah permukaan ramuan yang terskala."""
    center = get_potion_center()
    radii = get_effective_radii()
    a = np.arange(NUM_KEYS) * (2.0 * np.pi / NUM_KEYS)
    keys = center + np.stack([rx * np.cos(a), ry * np.sin(a)], axis=1)

    # Pastikan seluruh titik kunci berada di dalam batas KEY_LIMIT elips cairan
    q = (keys - center) / radii
    norms = np.linalg.norm(q, axis=1, keepdims=True)
    scale = np.where(norms > KEY_LIMIT, KEY_LIMIT / np.maximum(norms, 1e-9), 1.0)
    return center + q * scale * radii


def configure_particles(effects):
    """Sesuaikan posisi dan ukuran emitter partikel agar mengikuti CAULDRON_POS & CAULDRON_SCALE."""
    cx, cy = CAULDRON_POS
    s = CAULDRON_SCALE

    effects.x = cx
    effects.y = cy

    effects.fire.x = cx
    effects.fire.y = cy + 165.0 * s
    effects.fire.spawn_width = 80.0 * s
    effects.fire.spawn_height = 12.0 * s

    effects.bubble.x = cx
    effects.bubble.y = cy - 120.0 * s
    effects.bubble.spawn_width = 220.0 * s
    effects.bubble.spawn_height = 30.0 * s

    effects.smoke.x = cx
    effects.smoke.y = cy - 140.0 * s
    effects.smoke.spawn_width = 160.0 * s
    effects.smoke.spawn_height = 15.0 * s


def draw_scaled_cauldron():
    """Gambar kuali pada CAULDRON_POS dan CAULDRON_SCALE tanpa mengubah particles.py/spline.py."""
    cx, cy = CAULDRON_POS
    s = CAULDRON_SCALE

    rl.rl_push_matrix()
    rl.rl_translatef(float(cx - CAULDRON_X), float(cy - CAULDRON_Y), 0.0)
    rl.rl_translatef(float(CAULDRON_X), float(CAULDRON_Y), 0.0)
    rl.rl_scalef(float(s), float(s), 1.0)
    rl.rl_translatef(float(-CAULDRON_X), float(-CAULDRON_Y), 0.0)
    draw_cauldron(CAULDRON_X, CAULDRON_Y)
    rl.rl_pop_matrix()


def load_textures():
    """Muat aset. Bila berkas tidak ada, isi None agar kinematik.py memakai garis cadangan."""
    files = {
        "body": "assets/witch_mainbody.png",
        "upper": "assets/witch_upperarm.png",
        "forearm": "assets/witch_forearm.png",
        "hand": "assets/witch_hand.png",
    }
    textures = {}
    for key, name in files.items():
        tex = rl.load_texture(name)
        textures[key] = tex if tex.id != 0 else None
    return textures


def hand_tip(wrist):
    """Posisi ujung tangan (end effector IK) di koordinat layar."""
    return np.array(apply(wrist.world_matrix(), wrist.length, 0), float)


def smooth(value, target, dt, tau):
    """Penghalus eksponensial (low-pass)."""
    return value + (target - value) * (1.0 - math.exp(-dt / tau))


def draw_stick(tip_of_hand, tip_of_stick):
    """Tongkat pengaduk: garis dari tangan ke ujung tongkat."""
    rl.draw_line_ex(V(tip_of_hand), V(tip_of_stick), 9, WOOD)
    rl.draw_line_ex(V(tip_of_hand), V(tip_of_stick), 3, GOLD)


def draw_text_lines(lines, x, y, size=18, gap=24):
    """Gambar daftar (teks, warna) dari atas ke bawah."""
    for i, (text, color) in enumerate(lines):
        rl.draw_text(text, x, y + i * gap, size, color)


HELP_LINES = [
    "KONTROL",
    "kiri / kanan : kecepatan mengaduk",
    "E            : ease-in/out on/off",
    "M            : mode arc-length / t seragam",
    "mouse        : geser titik kunci jalur (saat mode edit)",
    "F            : api on/off",
    "atas / bawah : intensitas api",
    "[ / ]        : laju maksimum api",
    "SPASI        : jeda",
    "R            : reset",
    "D            : tampilkan/sembunyikan sendi lengan",
    "TAB          : tampilkan/sembunyikan jalur (mode edit)",
    "H            : tampilkan/sembunyikan bantuan",
]


# ---------------------------------------------------------------------
# main
# ---------------------------------------------------------------------
def main():
    rl.init_window(W, H, "Cooking Poison")
    rl.set_target_fps(FPS)

    textures = load_textures()
    shoulder, wrist, _ = build_arm(SHOULDER_POS, textures)
    elbow = wrist.parent
    path = Path(make_keys(PATH_RX, PATH_RY))
    effects = CauldronParticles(CAULDRON_X, CAULDRON_Y)
    configure_particles(effects)

    # Pemanasan: biarkan CCD menyusul target awal sebelum frame pertama
    for _ in range(30):
        follow_target(wrist, path.pos - STICK_VEC)
    stick_tip = hand_tip(wrist) + STICK_VEC
    prev_stick_tip = stick_tip.copy()

    stir_speed = 0.0
    track_err, ik_ms = 0.0, 0.0
    dragged, rejected = -1, False
    edit_mode, show_joints, show_help = True, False, True
    fire_intensity, fire_level = 1.0, 0

    while not rl.window_should_close():
        dt = min(rl.get_frame_time(), 0.05)

        # ---- input ----
        if rl.is_key_pressed(rl.KEY_RIGHT):
            path.faster()
        if rl.is_key_pressed(rl.KEY_LEFT):
            path.slower()
        if rl.is_key_pressed(rl.KEY_E):
            path.use_ease = not path.use_ease
        if rl.is_key_pressed(rl.KEY_M):
            path.use_arc_length = not path.use_arc_length
        if rl.is_key_pressed(rl.KEY_SPACE):
            path.toggle_pause()
        if rl.is_key_pressed(rl.KEY_TAB):
            edit_mode = not edit_mode
            dragged = -1
        if rl.is_key_pressed(rl.KEY_D):
            show_joints = not show_joints
        if rl.is_key_pressed(rl.KEY_H):
            show_help = not show_help
        if rl.is_key_pressed(rl.KEY_F):
            fire_intensity = 0.0 if fire_intensity > 0.0 else 1.0
        if rl.is_key_pressed(rl.KEY_UP):
            fire_intensity = min(1.0, fire_intensity + 0.25)
        if rl.is_key_pressed(rl.KEY_DOWN):
            fire_intensity = max(0.0, fire_intensity - 0.25)
        if rl.is_key_pressed(rl.KEY_RIGHT_BRACKET):
            fire_level = min(len(FIRE_RATE_LEVELS) - 1, fire_level + 1)
        if rl.is_key_pressed(rl.KEY_LEFT_BRACKET):
            fire_level = max(0, fire_level - 1)
        if rl.is_key_pressed(rl.KEY_R):
            effects.reset()
            init_keys = make_keys(PATH_RX, PATH_RY)
            path._apply(init_keys, *path._compute(init_keys))
            path.phase = 0.0
            path.pos = path.pts[0].copy()
            dragged, rejected = -1, False
            path.speed_target = SPEED_START
            path.speed_cmd = SPEED_START
            path.speed = 0.0
            path.speed_norm = 0.0
            path.use_ease = False
            path.use_arc_length = True
        effects.max_fire_rate = FIRE_RATE_LEVELS[fire_level]

        if edit_mode:
            mp = rl.get_mouse_position()
            mouse = np.array([mp.x, mp.y], dtype=float)
            if rl.is_mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
                dist = np.linalg.norm(path.keys - mouse, axis=1)
                if dist.min() < 14:
                    dragged = int(dist.argmin())
            if rl.is_mouse_button_released(rl.MOUSE_BUTTON_LEFT):
                dragged, rejected = -1, False
            if dragged >= 0:
                center = get_potion_center()
                radii = get_effective_radii()
                q = (mouse - center) / radii
                d = float(np.linalg.norm(q))
                clamped_q = q * (KEY_LIMIT / d) if d > KEY_LIMIT else q
                new_pt = center + clamped_q * radii

                keys = path.keys.copy()
                keys[dragged] = new_pt
                result = path._compute(keys)

                # Cek seluruh kurva sampel terhadap elips cairan yang terskala
                cq = (result[4] - center) / radii
                if np.all(np.sum(cq * cq, axis=1) <= CURVE_LIMIT * CURVE_LIMIT):
                    path._apply(keys, *result)
                    rejected = False
                else:
                    rejected = True

        # ---- 1. Spline: titik target ujung tongkat ----
        path.update(dt)

        # ---- 2. IK: tangan dibawa ke (titik target - vektor tongkat) ----
        t0 = rl.get_time()
        follow_target(wrist, path.pos - STICK_VEC)
        ik_ms = (rl.get_time() - t0) * 1000.0
        stick_tip = hand_tip(wrist) + STICK_VEC
        track_err = float(np.linalg.norm(stick_tip - path.pos))

        # ---- 3. Laju ujung tongkat dari hasil IK -> partikel ----
        raw_speed = float(np.linalg.norm(stick_tip - prev_stick_tip) / dt) if dt > 0 else 0.0
        if not path.paused:
            stir_speed = smooth(stir_speed, raw_speed, dt, SPEED_TAU)
            effects.update(dt, stir_speed, fire_intensity)
        else:
            stir_speed = 0
        prev_stick_tip = stick_tip
        stats = effects.get_stats()

        # ---- gambar ----
        rl.begin_drawing()
        draw_background()

        effects.draw_fire()

        body = textures.get("body")
        if body is not None:
            rl.draw_texture(
                body,
                int(SHOULDER_POS[0] + BODY_OFFSET[0] + BODY_DRAW_OFFSET[0]),
                int(SHOULDER_POS[1] + BODY_OFFSET[1] + BODY_DRAW_OFFSET[1]),
                rl.WHITE,
            )

        draw_scaled_cauldron()
        effects.draw_bubbles()
        draw_stick(hand_tip(wrist), stick_tip)
        draw_arm(shoulder, identity(), show_joints)
        effects.draw_smoke()

        if edit_mode:
            eff_radii = get_effective_radii()
            draw_dashed_ellipse(
                get_potion_center(),
                eff_radii[0] * KEY_LIMIT,
                eff_radii[1] * KEY_LIMIT,
                rl.Color(255, 255, 255, 160),
            )
            for a, b in zip(path.pts[:-1], path.pts[1:]):
                rl.draw_line_ex(V(a), V(b), 2, rl.Color(255, 80, 100, 200))
            for i, p in enumerate(path.keys):
                rl.draw_circle_v(V(p), 6, rl.RED if (i == dragged and rejected) else rl.ORANGE)
            rl.draw_circle_v(V(path.pos), 6, rl.YELLOW)

        # ---- pengukuran di layar ----
        ok = track_err <= TRACK_WARN_PX
        spline_speed = path.speed
        lines = [
            (
                f"SPLINE: target {path.speed_target:.0f} px/s | spline {spline_speed:.0f} px/s | fase {path.phase:.2f}"
                f" | panjang {path.length:.0f} px | {'arc-length' if path.use_arc_length else 't seragam'}"
                f" | ease {'ON' if path.use_ease else 'OFF'}{' | JEDA' if path.paused else ''}",
                rl.RAYWHITE,
            ),
            (
                f"Inverse Kinematik: galat pelacakan {track_err:.2f} px{'' if ok else '  (di luar jangkauan)'} | CCD {ik_ms:.2f} ms"
                f" | sendi: bahu {math.degrees(shoulder.angle):.0f}  siku {math.degrees(elbow.angle):.0f}"
                f"  tangan {math.degrees(wrist.angle):.0f} deg",
                rl.RAYWHITE if ok else rl.RED,
            ),
            (
                f"PARTIKEL: laju aduk (IK) {stir_speed:.0f} px/s | gelembung {stats['bubble_count']}"
                f" ({stats['bubble_rate']:.0f}/s) | api {stats['fire_count']} | asap {stats['smoke_count']}"
                f" | total {stats['total_count']}",
                rl.RAYWHITE,
            ),
            (
                f"api {fire_intensity * 100:.0f}% | laju maks api {FIRE_RATE_LEVELS[fire_level]}/s"
                f"   (H: bantuan)",
                rl.LIGHTGRAY,
            ),
        ]
        draw_text_lines(lines, 20, 16)
        rl.draw_fps(W - 100, 20)

        if show_help:
            rl.draw_rectangle(
                W - 430,
                60,
                410,
                24 * len(HELP_LINES) + 16,
                rl.Color(10, 12, 25, 215),
            )
            draw_text_lines(
                [(t, rl.RAYWHITE if i == 0 else rl.LIGHTGRAY) for i, t in enumerate(HELP_LINES)],
                W - 420,
                68,
                16,
                24,
            )

        rl.end_drawing()

    for tex in textures.values():
        if tex is not None:
            rl.unload_texture(tex)
    rl.close_window()


if __name__ == "__main__":
    main()