import pyray as rl

# Config
W, H = 1280, 720
FPS = 60

BG = rl.Color(22, 25, 43, 255)
FLOOR = rl.Color(42, 39, 57, 255)

def draw_background():
    rl.draw_rectangle(0, 0, W, H, BG)
    rl.draw_rectangle(0, 620, W, 100, FLOOR)

# main
def main():

    rl.init_window(W, H,"Cooking Poison")
    rl.set_target_fps(FPS)

    # gameloop
    while not rl.window_should_close():

        dt = min(rl.get_frame_time(), 0.05)

        rl.begin_drawing()

        draw_background()

        rl.draw_fps(W - 100, 20)

        rl.end_drawing()

    rl.close_window()

if __name__ == "__main__":
    main()