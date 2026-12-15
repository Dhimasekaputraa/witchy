import math
import pyray as rl
import math

SHOULDER_POS = (350,300)
BODY_OFFSET =(-140,-250)

ARM_CONFIG = {
    "upper": {
        "length": 91,
        "offset": (15.0, 0.0),
        "pad": 15.0,
        "scale_y": 1.0,
    },
    "forearm": {
        "length": 91,
        "offset": (40.0, 0.0),
        "pad": 0.0,
        "scale_y": 1.0,
    },
    "hand": {
        "length": 30,
        "offset": (30.0, 0.0),
        "pad": 0.0,
        "scale_y": 1.0,
    },
}

def matrix_multiplication(A, B):
  if len(A[0]) != len(B):
    raise ValueError("Number of columns in A must be equal to number of rows in B for multiplication.")
  result = [[0 for _ in range(len(B[0]))] for _ in range(len(A))]
  for i in range(len(A)):
    for j in range(len(B[0])):
      for k in range(len(B)):
        result[i][j] += A[i][k] * B[k][j]
  return result

def zero_matrix(rows, cols):
  return [[0 for _ in range(cols)] for _ in range(rows)]

def identity_matrix(size):
  return [[1 if i == j else 0 for j in range(size)] for i in range(size)]

def translate(tx, ty):
  return [[1, 0, tx],
          [0, 1, ty],
          [0, 0, 1]]

def rotate(theta):
    c, s = math.cos(theta), math.sin(theta)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]

def apply(M, x, y):
    return (M[0][0] * x + M[0][1] * y + M[0][2],
            M[1][0] * x + M[1][1] * y + M[1][2])

def identity():
    return [[1, 0, 0], [0, 1, 0], [0, 0, 1]]

#Memberi batas kebebasan agar tangan bengkok natural
def clamp(val, min_val, max_val):
    return max(min_val, min(val, max_val))

class Node:
    def __init__(self, name, length, offset=(0, 0), texture=None, 
                 texture_offset = (0,0), texture_pad = (0,0), texture_scale = 1.0,
                 min_angle=-math.pi, max_angle=math.pi, gambar_anak_dahulu = False):
        self.name = name
        self.length = length
        self.L = translate(*offset)
        self.angle = 0.0
        self.texture = texture

        #Untuk bisa memodifikasi penempatan gambar
        self.texture_offset = texture_offset
        self.texture_pad = texture_pad
        self.texture_scale = texture_scale

        #Batas kebebasan rotasi
        self.min_angle = min_angle
        self.max_angle = max_angle

        #Mengontrol urutan layer untuk tekstur
        self.gambar_anak_dahulu = gambar_anak_dahulu

        self.parent = None
        self.children = []

    def add_child(self, child):
        child.parent = self
        self.children.append(child)
        return child

    def local_matrix(self):
        return matrix_multiplication(self.L, rotate(self.angle))

    def world_matrix(self):
        if self.parent is None:
            return self.local_matrix()
        return matrix_multiplication(self.parent.world_matrix(), self.local_matrix())
    
def draw(node, M, debug_mode):
    M = matrix_multiplication(M, node.local_matrix())

    #Gambar anak sebelum node ini
    if node.gambar_anak_dahulu:
        for child in node.children:
            draw(child, M, debug_mode)

    x0, y0 = apply(M, 0, 0)
    x1, y1 = apply(M, node.length, 0)

    world_angle_deg = math.degrees(math.atan2(y1 - y0, x1 - x0))

    if node.texture is not None:
        ox, oy = node.texture_offset
        draw_width = node.length + ox + node.texture_pad
        draw_height = node.texture.height * node.texture_scale

        source_rec = rl.Rectangle(0, 0, node.texture.width, node.texture.height)
        dest_rec = rl.Rectangle(x0, y0, draw_width, draw_height)
        origin = rl.Vector2(ox, (draw_height / 2.0) + oy)
        rl.draw_texture_pro(node.texture, source_rec, dest_rec, origin, world_angle_deg, rl.WHITE)
    else:
        rl.draw_line_ex((x0, y0), (x1, y1), 10, rl.DARKGRAY)

    if debug_mode:
        rl.draw_circle(int(x0), int(y0), 4, rl.ORANGE)

    #gambar anak setelah node ini
    if not node.gambar_anak_dahulu:
        for child in node.children:
            draw(child, M, debug_mode)


def ccd(end_node, target, max_iteration=15, tolerance=0.5,
        tangan_sejajar = True, hand_world_angle = 0.0):
    chain = []
    current_node = end_node
    while current_node is not None:
        chain.append(current_node)
        current_node = current_node.parent
    target_x, target_y = target

    for _ in range(max_iteration):
        tip_x, tip_y = apply(end_node.world_matrix(), end_node.length, 0)
        if math.hypot(target_x - tip_x, target_y - tip_y) <= tolerance:
            break

        for node in chain:
            node_x, node_y = apply(node.world_matrix(), 0, 0)
            tip_x, tip_y = apply(end_node.world_matrix(), end_node.length, 0)

            v_tip_x, v_tip_y = tip_x - node_x, tip_y - node_y
            v_target_x, v_target_y = target_x - node_x, target_y - node_y

            len_v_tip = math.hypot(v_tip_x, v_tip_y)
            len_v_target = math.hypot(v_target_x, v_target_y)
            if len_v_tip < 0.001 or len_v_target < 0.001:
                continue

            v_tip_x /= len_v_tip
            v_tip_y /= len_v_tip
            v_target_x /= len_v_target
            v_target_y /= len_v_target

            cross_product = v_tip_x * v_target_y - v_tip_y * v_target_x
            dot_product = v_tip_x * v_target_x + v_tip_y * v_target_y
            turning_angle = math.atan2(cross_product, dot_product)

            node.angle += turning_angle
            node.angle = clamp(node.angle, node.min_angle, node.max_angle)

            #menjaga tangan agar tetap horizontal saat mengaduk
            if tangan_sejajar and end_node.parent is not None:
                parent_angle = 0.0
                p = end_node.parent
                while p is not None:
                    parent_angle += p.angle
                    p = p.parent
                end_node.angle = clamp(hand_world_angle - parent_angle,
                                        end_node.min_angle,
                                        end_node.max_angle)

def follow_target(end_node, target_source, *args, max_iteration=15, tolerance=0.5,
                  tangan_sejajar=True, hand_world_angle=0.0):
    raw_pos = target_source(*args) if callable(target_source) else target_source
    target = (float(raw_pos[0]), float(raw_pos[1]))
    ccd(
        end_node, target,
        max_iteration=max_iteration,
        tolerance=tolerance,
        tangan_sejajar=tangan_sejajar,
        hand_world_angle=hand_world_angle
    )
    return target


def build_arm(root_pos, textures, arm_config=None):

    cfg = {part: vals.copy() for part, vals in ARM_CONFIG.items()}
    if arm_config:
        for part, vals in arm_config.items():
            if part in cfg:
                cfg[part].update(vals)

    upper_len = cfg["upper"]["length"]
    forearm_len = cfg["forearm"]["length"]
    hand_len = cfg["hand"]["length"]

    shoulder = Node(
        "UpperArm",
        length=upper_len,
        offset=root_pos,
        texture=textures.get("upper"),
        texture_offset=cfg["upper"]["offset"],
        texture_pad=cfg["upper"]["pad"],
        texture_scale=cfg["upper"]["scale_y"],
        min_angle=math.radians(-90),
        max_angle=math.radians(135),
    )

    elbow = shoulder.add_child(Node(
        "Forearm",
        length=forearm_len,
        offset=(upper_len, 0),
        texture=textures.get("forearm"),
        texture_offset=cfg["forearm"]["offset"],
        texture_pad=cfg["forearm"]["pad"],
        texture_scale=cfg["forearm"]["scale_y"],
        min_angle=math.radians(-145),
        max_angle=math.radians(0),
        gambar_anak_dahulu=True,
    ))

    wrist = elbow.add_child(Node(
        "Hand",
        length=hand_len,
        offset=(forearm_len, 0),
        texture=textures.get("hand"),
        texture_offset=cfg["hand"]["offset"],
        texture_pad=cfg["hand"]["pad"],
        texture_scale=cfg["hand"]["scale_y"],
        min_angle=math.radians(-60),
        max_angle=math.radians(85),
    ))

    rest_angles = {
        shoulder: math.radians(80),
        elbow: math.radians(-15),
        wrist: math.radians(0),
    }
    for node, angle in rest_angles.items():
        node.angle = angle

    return shoulder, wrist, rest_angles


#Testing modul
def main():
    rl.init_window(800, 600, "IK Module")
    rl.set_target_fps(60)

    textures = {
        "body": rl.load_texture("assets/witch_mainbody.png"),
        "upper": rl.load_texture("assets/witch_upperarm.png"),
        "hand": rl.load_texture("assets/witch_hand.png"),
        "forearm": rl.load_texture("assets/witch_forearm.png"),
    }

    shoulder, wrist, rest_angles = build_arm(root_pos=SHOULDER_POS, textures=textures)

    line_start = (450.0, 180.0)
    line_end = (450.0, 420.0)

    def dummy_line_path(elapsed_time):
        t = (math.sin(elapsed_time * 2.0) + 1.0) / 2.0
        x = line_start[0] + (line_end[0] - line_start[0]) * t
        y = line_start[1] + (line_end[1] - line_start[1]) * t
        return (x, y)

    use_dummy_line = False
    elapsed = 0.0
    active_target = None
    debug_mode = True
    elbow = wrist.parent
    while not rl.window_should_close():
        dt = rl.get_frame_time()
        elapsed += dt

        if rl.is_key_pressed(rl.KEY_SPACE):
            use_dummy_line = not use_dummy_line
            active_target = None
        if rl.is_key_pressed(rl.KEY_D):
            debug_mode = not debug_mode

        if use_dummy_line:
            active_target = follow_target(wrist, dummy_line_path, elapsed)
        else:
            if rl.is_mouse_button_down(rl.MOUSE_BUTTON_LEFT):
                mouse_pos = (rl.get_mouse_x(), rl.get_mouse_y())
                active_target = follow_target(wrist, mouse_pos)
            else:
                active_target = None
                for node, rest_angle in rest_angles.items():
                    node.angle += (rest_angle - node.angle) * 0.1

        # Kalkulasi data
        ee_x, ee_y = apply(wrist.world_matrix(), wrist.length, 0)
        sh_x, sh_y = apply(shoulder.world_matrix(), 0, 0)

        shoulder_deg = math.degrees(shoulder.angle)
        elbow_deg = math.degrees(elbow.angle)
        wrist_deg = math.degrees(wrist.angle)

        fps = rl.get_fps()
        delay_ms = dt * 1000.0

        # Radius jangkauan maksimum dari pangkal bahu
        max_reach = shoulder.length + elbow.length + wrist.length
        is_out_of_reach = False
        err_dist = 0.0

        if active_target is not None:
            tx, ty = active_target
            err_x = tx - ee_x
            err_y = ty - ee_y
            err_dist = math.hypot(err_x, err_y)
            dist_from_shoulder = math.hypot(tx - sh_x, ty - sh_y)

            target_str = f"Target      : ({tx:.1f}, {ty:.1f})"

            # Di luar jangkauan jika jarak dari bahu > panjang total lengan,
            # atau solver CCD tidak bisa mencapai toleransi karena limit sudut/tangan sejajar
            if dist_from_shoulder > max_reach or err_dist > 1.0:
                is_out_of_reach = True
                reason = "Melebihi radius maks" if dist_from_shoulder > max_reach else "Terbatas sudut sendi"
                error_str = f"Galat (Err) : TARGET DI LUAR JANGKAUAN ({reason} | {err_dist:.2f} px)"
            else:
                error_str = f"Galat (Err) : {err_dist:.2f} px (dx: {err_x:+.1f}, dy: {err_y:+.1f})"
        else:
            target_str = "Target      : None (Rest)"
            error_str = "Galat (Err) : -"

        rl.begin_drawing()
        rl.clear_background(rl.RAYWHITE)

        if use_dummy_line:
            rl.draw_line_ex(line_start, line_end, 3, rl.LIGHTGRAY)

        body_tex = textures["body"]
        if body_tex.id != 0:
            body_x = int(SHOULDER_POS[0] + BODY_OFFSET[0])
            body_y = int(SHOULDER_POS[1] + BODY_OFFSET[1])
            rl.draw_texture(body_tex, body_x, body_y, rl.WHITE)

        draw(shoulder, identity(), debug_mode=debug_mode)

        # Visualisasi titik end-effector (biru) dan target (merah)
        rl.draw_circle(int(ee_x), int(ee_y), 4, rl.BLUE)
        if active_target is not None:
            rl.draw_circle(int(active_target[0]), int(active_target[1]), 6, rl.RED)
            if debug_mode:
                rl.draw_line_ex((ee_x, ee_y), active_target, 1, rl.RED)
                # Opsional: gambar lingkaran batas jangkauan maksimum dari bahu
                rl.draw_circle_lines(int(sh_x), int(sh_y), int(max_reach), rl.LIGHTGRAY)

        # --- Render Informasi di Layar ---
        mode_text = "Mengikuti garis" if use_dummy_line else "Mengikuti Mouse"
        rl.draw_text(f"Mode: {mode_text} [Spasi: Ganti | D: Debug]", 15, 15, 16, rl.DARKGRAY)

        hud_lines = [
            error_str,
            target_str,
            f"End-Effector: ({ee_x:.1f}, {ee_y:.1f})",
            f"Sudut Bahu  : {shoulder_deg:6.2f} deg",
            f"Sudut Siku  : {elbow_deg:6.2f} deg",
            f"Sudut Perg. : {wrist_deg:6.2f} deg",
        ]
        start_y = 45
        for i, line in enumerate(hud_lines):
            color = rl.RED if (i == 0 and is_out_of_reach) else rl.BLACK
            rl.draw_text(line, 15, start_y + i * 20, 16, color)
    
        # Performa (FPS & ms delay) 
        perf_text = f"FPS: {fps} | Delay: {delay_ms:.2f} ms"
        text_width = rl.measure_text(perf_text, 16)
        rl.draw_text(perf_text, 800 - text_width - 15, 15, 16, rl.DARKGREEN)

        rl.end_drawing()

    for tex in textures.values():
        if tex.id != 0:
            rl.unload_texture(tex)
    rl.close_window()

if __name__ == "__main__":
    main()