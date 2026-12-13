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




class Node:
    def __init__(self, name, length, radius = 7,offset=(0, 0), color=rl.DARKGRAY, node_color=rl.ORANGE):
        self.name = name
        self.length = length            
        self.radius = radius             
        self.L =  translate(*offset)     
        self.angle = 0.0                
        self.color = color
        self.node_color = node_color
        self.parent = None
        self.children = []
        self.selected = False

    def add_child(self, child):
        child.parent = self
        self.children.append(child)
        return child

    def local_matrix(self):
        return  matrix_multiplication(self.L,  rotate(self.angle))

    def world_matrix(self):
        if self.parent is None:
            return self.local_matrix()
        return  matrix_multiplication(self.parent.world_matrix(), self.local_matrix())

def draw(node, M):
    M =  matrix_multiplication(M, node.local_matrix())    
    x0, y0 =  apply(M, 0, 0)                 
    x1, y1 =  apply(M, node.length, 0)       
    rl.draw_line_ex((x0, y0), (x1, y1), 10, node.color)
    rl.draw_circle(int(x0), int(y0), node.radius, node.node_color)
    for child in node.children:
        draw(child, M) 


def ccd(end_node,target, max_iteration = 15, tolerance= 0.1):
    #Buat rantai kinematik dari end affector ke root
    chain = []
    current_node = end_node
    while current_node is not None:
        chain.append(current_node)
        current_node = current_node.parent
    target_x, target_y = target

    for _ in range(max_iteration):
        tip_x, tip_y =  apply(end_node.world_matrix(), end_node.length, 0)
        distance = math.hypot(target_x - tip_x, target_y - tip_y)
        if distance <= tolerance:
            break
        #iterasi tiap node
        for node in chain:
            node_x, node_y =  apply(node.world_matrix(),0,0)
            tip_x, tip_y =  apply(end_node.world_matrix(),node.length,0)

            #vector dari joint sekarang ke end effector
            v_tip_x = tip_x - node_x
            v_tip_y = tip_y - node_y
            #vector dari joint sekarang ke target
            v_target_x = target_x - node_x
            v_target_y = target_y - node_y
            #panjang joint ke end effector
            len_v_tip = math.hypot(v_tip_x, v_tip_y)
            #panjang joint ke target
            len_v_target = math.hypot(v_target_x, v_target_y)
            if len_v_tip < 0.001 or len_v_target < 0.001:
                continue
            #normalisasi vektor
            v_tip_x = v_tip_x / len_v_tip
            v_tip_y = v_tip_y / len_v_tip
            v_target_x = v_target_x / len_v_target
            v_target_y = v_target_y / len_v_target
            #hitung sudut antara vektor
            cross_product = v_tip_x * v_target_y - v_tip_y * v_target_x
            dot_product = v_tip_x * v_target_x + v_tip_y * v_target_y
            turning_angle = math.atan2(cross_product, dot_product)
            #aplikasikan rotasi ke node
            node.angle += turning_angle

