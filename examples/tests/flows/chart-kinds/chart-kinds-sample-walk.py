import random


def on_message(msg, send):
    last = context.get("last", 20.0)
    value = round(last + random.uniform(-1, 1), 2)
    context.set("last", value)
    return {"payload": value}
