# Exponential moving average of the raw sensor value
ALPHA = 0.3


async def on_message(msg, send):
    raw = float(msg["payload"])
    prev = context.get("ema", raw)
    ema = round(ALPHA * raw + (1 - ALPHA) * prev, 1)
    context.set("ema", ema)

    msg["payload"] = ema
    msg["raw"] = raw
    await send(msg)
