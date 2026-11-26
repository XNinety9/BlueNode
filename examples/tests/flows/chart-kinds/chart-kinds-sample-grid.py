import math


def on_message(msg, send):
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return {"payload": [{"x": f"{h}h", "y": d, "value": round(max(0, 5 * math.sin((h - 6) / 24 * math.pi * 2)) + (2 if i > 4 else 0), 1)}
                        for i, d in enumerate(days) for h in range(24)]}
