import math


def on_message(msg, send):
    points = [[t, round(3 - 0.12 * t + 0.4 * math.sin(t), 2), round(1 + (t + 5) / 5, 1)] for t in range(-5, 21)]
    return {"payload": points}
