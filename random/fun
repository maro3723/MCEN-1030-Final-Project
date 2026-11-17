import math

speed = float(input("Launch speed (m/s): "))
angle = math.radians(float(input("Launch angle (degrees): ")))

gravity = 9.81
flight_time = 2 * speed * math.sin(angle) / gravity
range_m = speed * flight_time * math.cos(angle)
max_height = (speed * math.sin(angle)) ** 2 / (2 * gravity)

print(f"Time in air: {flight_time:.2f} seconds")
print(f"Distance: {range_m:.2f} meters")
print(f"Maximum height: {max_height:.2f} meters")

import turtle

screen = turtle.Screen()
screen.bgcolor("black")

pen = turtle.Turtle()
pen.speed(0)
pen.width(2)

colors = ["cyan", "magenta", "yellow", "lime", "white"]

for step in range(120):
    pen.color(colors[step % len(colors)])
    pen.forward(step * 2)
    pen.right(59)


pen.goto(-100, -300)
pen.color("lime")
pen.write("Hello, ", move=True, align="left", font=("Arial", 24, "bold"))
pen.color("cyan")
pen.write("GitHub!", align="left", font=("Arial", 24, "bold"))

turtle.done()


import math
import random
import turtle

screen = turtle.Screen()
screen.setup(width=900, height=700)
screen.bgcolor("#080b24")
screen.title("Python Fireworks")
screen.tracer(0)

# Draw stars that stay in the background
stars = turtle.Turtle()
stars.hideturtle()
stars.penup()

for _ in range(100):
    stars.goto(random.randint(-440, 440), random.randint(-330, 330))
    stars.dot(random.randint(1, 3), "white")

# Add a title and instructions
text = turtle.Turtle()
text.hideturtle()
text.penup()
text.color("white")
text.goto(0, 300)
text.write("PYTHON FIREWORKS", align="center", font=("Arial", 22, "bold"))
text.goto(0, 270)
text.write("Click anywhere or press SPACE to launch!", align="center",
           font=("Arial", 12, "normal"))

# This turtle draws the moving sparks
pen = turtle.Turtle()
pen.hideturtle()
pen.penup()
pen.speed(0)

colors = ["cyan", "magenta", "yellow", "orange", "lime", "white"]
particles = []


def make_burst(x, y):
    """Create a burst of sparks at the chosen position."""
    burst_color = random.choice(colors)

    for _ in range(55):
        angle = random.uniform(0, 2 * math.pi)
        speed = random.uniform(2, 7)

        particles.append({
            "x": x,
            "y": y,
            "vx": math.cos(angle) * speed,
            "vy": math.sin(angle) * speed,
            "color": random.choice([burst_color, burst_color, "white"]),
            "life": random.randint(35, 60),
        })


def random_firework():
    """Launch a firework at a random spot."""
    make_burst(random.randint(-350, 350), random.randint(-200, 200))


def animate():
    """Move and redraw the sparks for the next animation frame."""
    pen.clear()
    still_alive = []

    for spark in particles:
        spark["x"] += spark["vx"]
        spark["y"] += spark["vy"]
        spark["vy"] -= 0.12  # Gravity pulls the sparks down
        spark["life"] -= 1

        if spark["life"] > 0:
            pen.goto(spark["x"], spark["y"])
            pen.dot(max(2, spark["life"] // 8), spark["color"])
            still_alive.append(spark)

    particles[:] = still_alive
    screen.update()
    screen.ontimer(animate, 25)


screen.onclick(make_burst)
screen.onkey(random_firework, "space")
screen.listen()

# Add automatic fireworks, too
def automatic_firework():
    random_firework()
    screen.ontimer(automatic_firework, random.randint(700, 1500))


animate()
screen.ontimer(automatic_firework, 500)
turtle.done()


