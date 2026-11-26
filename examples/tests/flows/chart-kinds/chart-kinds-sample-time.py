import math, time


def on_message(msg, send):
    now = time.time() * 1000
    data = [[{"x": now - (40 - i) * 60000, "y": round(20 + 3 * math.sin(i / 5) + s, 2)} for i in range(40)] for s in (0, 2.5)]
    return {"payload": [{"series": ["Living room", "Kitchen"], "data": data, "labels": [""]}]}
