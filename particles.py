import pyray as rl
import random

def lerp(a,b,t):
    return a+(b-a)*t

def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))

def lerp_color(start,end,t):
   return tuple(int(lerp(a,b,t)) for a, b in zip(start,end))

def gradient_color(colors,t):
    t=clamp(t, 0.0, 1.0)
    if len(colors) == 1:
      return colors[0]
    segment_count = len(colors)-1
    position = t * segment_count
    segment_index = min(int(position), segment_count-1)
    local_t = position - segment_index
    return lerp_color(colors[segment_index], colors[segment_index+1], local_t)

class Particle:
  def __init__(
        self, 
        x, y, 
        vx, vy, 
        lifetime, 
        ax=0.0, ay=0.0, 
        size=5, 
        end_size_scale=1.0,
        colors=((255, 161, 0, 255),)):
    self.x = x
    self.y = y
    self.vx = vx
    self.vy = vy
    self.ax = ax
    self.ay = ay
    self.age = 0.0
    self.lifetime = lifetime
    self.size = size
    self.colors = colors
    self.end_size_scale = end_size_scale

  def update(self, dt):
    self.vx += self.ax*dt
    self.vy += self.ay*dt

    self.x += self.vx * dt
    self.y += self.vy * dt

    self.age += dt

  def alive(self):
    return self.age<self.lifetime

  def draw(self, soft=False):
    t=clamp(self.age/self.lifetime, 0.0, 1.0)

    current_size = lerp(self.size, self.size * self.end_size_scale, t)

    r,g,b,a = gradient_color(self.colors, t)
    current_color = rl.Color(r,g,b,a)

    if soft:
       rl.draw_circle_gradient((int(self.x),int(self.y)),current_size,current_color,rl.Color(r,g,b,0))

    else :
        rl.draw_circle(int(self.x),int(self.y),current_size,current_color)

class Emitter:
  def __init__(self,
               x,y,rate,
               spawn_width=0.0, 
               spawn_height=0.0,
               vx_range=(-40,40),
               vy_range=(-120,-60), 
               ax=0.0,
               ay=-20.0,
               outward_velocity_factor=0.0,
               lifetime_range=(2.0,2.0),
               size_range=(5,5),
               end_size_scale=1.0,
               colors=((255, 161, 0, 255),)):
    self.x=x
    self.y=y
    self.rate=rate
    self.carry=0.0
    self.spawn_width=spawn_width
    self.spawn_height=spawn_height
    self.vx_range=vx_range
    self.vy_range=vy_range
    self.ax=ax
    self.ay=ay
    self.outward_velocity_factor = outward_velocity_factor
    self.lifetime_range=lifetime_range
    self.size_range=size_range
    self.end_size_scale = end_size_scale 
    self.colors=colors

  def emit(self,dt,particles):
    spawn_amount = self.rate * dt + self.carry #accumulated emission amount, including fractions
    spawn_count = int(spawn_amount) #actual number of particles to make
    self.carry = spawn_amount - spawn_count

    for _ in range(spawn_count):
      spawn_x = self.x + random.uniform(-self.spawn_width / 2,self.spawn_width / 2)
      spawn_y = self.y + random.uniform(-self.spawn_height / 2,self.spawn_height / 2)

      offset_x = spawn_x - self.x

      vx=(random.uniform(*self.vx_range)+offset_x*self.outward_velocity_factor)
      p = Particle(x=spawn_x, 
                   y=spawn_y, 
                   vx=vx, 
                   vy=random.uniform(*self.vy_range), 
                   lifetime=random.uniform(*self.lifetime_range),
                   ax=self.ax, 
                   ay=self.ay, 
                   size=random.uniform(*self.size_range),
                   colors=self.colors, 
                   end_size_scale=self.end_size_scale) 
      #the * part is just unpacking e.g we got example=(1,2) then using random.uniform with *example will be random.uniform(1,2) thankies TFWR
      particles.append(p)

class CauldronParticles:
  def __init__(self,x,y):
    self.x = x
    self.y = y

    self.fire_particles = []
    self.bubble_particles = []
    self.smoke_particles = []

    self.max_fire_rate = 180
    self.max_smoke_rate = 60
    self.min_bubble_rate = 5
    self.max_bubble_rate = 60
    self.reference_stir_speed = 200.0

    self.fire = Emitter(
      x=self.x,
      y=self.y + 165,
      rate=self.max_fire_rate,
      spawn_width=80,
      spawn_height=12,
      vx_range=(-10, 10),
      vy_range=(-30, -10),
      ax=0.0,
      ay=-240,
      outward_velocity_factor=3.5,
      lifetime_range=(0.7, 1.0),
      
      size_range=(8, 16),
      end_size_scale=0.2,
      colors=((255, 240, 150, 200),(255, 180, 40, 133),(255, 80, 15, 67),(150, 20, 5, 0))
    )
    self.bubble = Emitter(
      x=self.x,
      y=self.y - 120,
      rate=self.min_bubble_rate,
      spawn_width=220,
      spawn_height=30,
      vx_range=(-15, 15),
      vy_range=(-60, -30),
      ax=0.0,
      ay=-10,
      lifetime_range=(0.5, 1.2),
      size_range=(3, 8),
      end_size_scale=1.5,
      colors=((120, 240, 100, 180),),
    )
    self.smoke = Emitter(
      x=self.x,
      y=self.y - 140,
      rate=self.max_smoke_rate,
      spawn_width=160,
      spawn_height=15,
      vx_range=(-25, 25),
      vy_range=(-40, -20),
      ay=-5,
      lifetime_range=(3.0, 4.5),
      size_range=(10, 20),
      end_size_scale=2.5,
      colors=((150, 150, 160, 80),(150, 150, 160, 0)),
    )

  def update(self, dt, stir_speed, fire_intensity):
    fire_intensity = clamp(fire_intensity, 0.0, 1.0)
    stir_factor = clamp(stir_speed / self.reference_stir_speed,0.0,1.0)

    # Emission rates
    self.fire.rate = self.max_fire_rate * fire_intensity
    self.smoke.rate = self.max_smoke_rate * fire_intensity
    self.bubble.rate = lerp(self.min_bubble_rate,self.max_bubble_rate,stir_factor)

    # Particle emission
    self.fire.emit(dt, self.fire_particles)
    self.bubble.emit(dt, self.bubble_particles)
    self.smoke.emit(dt, self.smoke_particles)

    # Simulation and lifetime management
    self.fire_particles = update_particles(self.fire_particles, dt)
    self.bubble_particles = update_particles(self.bubble_particles, dt)
    self.smoke_particles = update_particles(self.smoke_particles, dt)

  def draw_fire(self):
    rl.begin_blend_mode(rl.BLEND_ADDITIVE)

    for p in self.fire_particles:
      p.draw()

    rl.end_blend_mode()

  def draw_bubbles(self):
    for p in self.bubble_particles:
      p.draw()

  def draw_smoke(self):
    for p in self.smoke_particles:
      p.draw(soft=True)

  def get_stats(self):
    return {
      "fire_count": len(self.fire_particles),
      "bubble_count": len(self.bubble_particles),
      "smoke_count": len(self.smoke_particles),
      "total_count": (
          len(self.fire_particles)
          + len(self.bubble_particles)
          + len(self.smoke_particles)
      ),
      "fire_rate": self.fire.rate,
      "bubble_rate": self.bubble.rate,
      "smoke_rate": self.smoke.rate
    }

  def reset(self):
    self.fire_particles.clear()
    self.bubble_particles.clear()
    self.smoke_particles.clear()

    self.fire.carry = 0.0
    self.bubble.carry = 0.0
    self.smoke.carry = 0.0


def update_particles(particles, dt):
    for p in particles:
        p.update(dt)

    return [p for p in particles if p.alive()]

def draw_cauldron(x, y):
    x = int(x)
    y = int(y)

    body_color = rl.Color(90, 98, 115, 255)
    dark_color = rl.Color(50, 55, 68, 255)
    rim_color = rl.Color(115, 123, 139, 255)

    potion_color = rl.Color(95, 215, 145, 255)
    potion_edge = rl.Color(45, 140, 105, 255)

    # Legs
    rl.draw_rectangle(
        x - 145, y + 100, 35, 44, dark_color
    )
    rl.draw_rectangle(
        x + 110, y + 100, 35, 44, dark_color
    )

    # Pot body and shading
    rl.draw_ellipse(
        x, y + 5, 180, 135, dark_color
    )
    rl.draw_ellipse(
        x, y - 12, 180, 125, body_color
    )

    # Rim
    rl.draw_ellipse(
        x, y - 110, 180, 48, dark_color
    )
    rl.draw_ellipse(
        x, y - 120, 180, 48, rim_color
    )

    # Potion surface
    rl.draw_ellipse(
        x, y - 120, 166, 36, potion_edge
    )
    rl.draw_ellipse(
        x, y - 120, 155, 30, potion_color
    )

def main():
    WIDTH, HEIGHT = 1280, 720
    CAULDRON_X = 640
    CAULDRON_Y = 450
    rl.init_window(WIDTH, HEIGHT, "Particle Test")
    rl.set_target_fps(60)

    effects = CauldronParticles(CAULDRON_X, CAULDRON_Y)

    fire_intensity = 1.0
    stir_speed = 0.0

    fire_rate_levels = (180, 300, 500, 750, 1000, 2000, 3000)
    fire_rate_level = 0

    while not rl.window_should_close():
        dt = rl.get_frame_time()
        # Particle density controls
        if rl.is_key_pressed(rl.KEY_E):
            fire_rate_level += 1

        if rl.is_key_pressed(rl.KEY_Q):
            fire_rate_level -= 1

        fire_rate_level = clamp(
            fire_rate_level,
            0,
            len(fire_rate_levels) - 1
            )

        effects.max_fire_rate = fire_rate_levels[fire_rate_level]

        # Fire intensity
        if rl.is_key_pressed(rl.KEY_UP):
            fire_intensity += 0.25

        if rl.is_key_pressed(rl.KEY_DOWN):
            fire_intensity -= 0.25

        fire_intensity = clamp(fire_intensity, 0.0, 1.0)

        # Toggle fire
        if rl.is_key_pressed(rl.KEY_F):
            if fire_intensity > 0.0:
                fire_intensity = 0.0
            else:
                fire_intensity = 1.0

        # Simulated stirring speed
        if rl.is_key_pressed(rl.KEY_RIGHT):
            stir_speed += 50.0

        if rl.is_key_pressed(rl.KEY_LEFT):
            stir_speed -= 50.0

        stir_speed = clamp(stir_speed, 0.0, 300.0)

        # Reset
        if rl.is_key_pressed(rl.KEY_R):
            effects.reset()

        # Update particle system
        effects.update(dt, stir_speed, fire_intensity)

        # Retrieve current measurements
        stats = effects.get_stats()

        # Rendering
        rl.begin_drawing()
        rl.clear_background(rl.Color(20, 24, 36, 255))

        draw_cauldron(CAULDRON_X, CAULDRON_Y)
        effects.draw_fire()
        
        effects.draw_bubbles()
        effects.draw_smoke()

        # Debug information
        rl.draw_fps(20, 20)

        rl.draw_text(
            f"Fire: {stats['fire_count']}",
            20, 50, 20, rl.ORANGE
        )

        rl.draw_text(
            f"Bubbles: {stats['bubble_count']}",
            20, 75, 20, rl.GREEN
        )

        rl.draw_text(
            f"Smoke: {stats['smoke_count']}",
            20, 100, 20, rl.GRAY
        )

        rl.draw_text(
            f"Total: {stats['total_count']}",
            20, 125, 20, rl.WHITE
        )

        rl.draw_text(
            f"Fire intensity: {fire_intensity * 100:.0f}%",
            20, 160, 20, rl.WHITE
        )

        rl.draw_text(
            f"Stirring speed: {stir_speed:.1f} px/s",
            20, 185, 20, rl.WHITE
        )

        rl.draw_text(
            f"Fire rate: {stats['fire_rate']:.1f}/s",
            20, 220, 20, rl.ORANGE
        )

        rl.draw_text(
            f"Bubble rate: {stats['bubble_rate']:.1f}/s",
            20, 245, 20, rl.GREEN
        )

        rl.draw_text(
            f"Smoke rate: {stats['smoke_rate']:.1f}/s",
            20, 270, 20, rl.GRAY
        )

        rl.end_drawing()

    rl.close_window()

if __name__ == "__main__":
  main()