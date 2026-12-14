import math
import pyray as rl
import math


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

def clamp(val, min_val, max_val):
    return max(min_val, min(val, max_val))

class Node:
    def __init__(self, name, length, offset=(0, 0), texture=None,
                 min_angle=-math.pi, max_angle=math.pi):
        self.name = name
        self.length = length
        self.L = translate(*offset)
        self.angle = 0.0
        self.texture = texture
        self.min_angle = min_angle
        self.max_angle = max_angle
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
    
def build_arm(node):
   return 

def draw(node, M):
    M = matrix_multiplication(M, node.local_matrix())
    x0, y0 = apply(M, 0, 0)
    x1, y1 = apply(M, node.length, 0)

    world_angle_deg = math.degrees(math.atan2(y1 - y0, x1 - x0))

    if node.texture is not None:
        source_rec = rl.Rectangle(0, 0, node.texture.width, node.texture.height)
        dest_rec = rl.Rectangle(x0, y0, node.length, node.texture.height)
        origin = rl.Vector2(0, node.texture.height / 2)
        rl.draw_texture_pro(node.texture, source_rec, dest_rec, origin, world_angle_deg, rl.WHITE)
    else:
        rl.draw_line_ex((x0, y0), (x1, y1), 10, rl.DARKGRAY)

    rl.draw_circle(int(x0), int(y0), 4, rl.ORANGE)

    for child in node.children:
        draw(child, M)


def ccd(end_node, target, max_iteration=15, tolerance=0.5):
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

def build_arm(root_pos, textures, lengths=(140, 120, 60)):
   
    upper_len, forearm_len, hand_len = lengths

    shoulder = Node(
        "UpperArm", length=upper_len, offset=root_pos, texture=textures["upper"],
        min_angle=math.radians(-90), max_angle=math.radians(90)
    )
    elbow = shoulder.add_child(Node(
        "Forearm", length=forearm_len, offset=(upper_len, 0), texture=textures["forearm"],
        min_angle=math.radians(-145), max_angle=math.radians(0)
    ))
    wrist = elbow.add_child(Node(
        "Hand", length=hand_len, offset=(forearm_len, 0), texture=textures["hand"],
        min_angle=math.radians(-45), max_angle=math.radians(45)
    ))

    rest_angles = {
        shoulder: math.radians(80),
        elbow: math.radians(-15),
        wrist: math.radians(0)
    }
    for node, angle in rest_angles.items():
        node.angle = angle
    return shoulder, wrist, rest_angles