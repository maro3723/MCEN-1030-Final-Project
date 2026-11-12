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

turtle.done()