import random

# Simulated sensor so the demo works without hardware.
# Replace it with the "Living temp" MQTT node when you have a real one.
async def on_message(msg, send):
    t = context.get("t", 22.0)
    t = min(27.5, max(19.5, t + random.uniform(-0.45, 0.47)))
    context.set("t", t)
    msg["payload"] = round(t, 2)
    msg["topic"] = "home/living/temperature"
    await send(msg)
