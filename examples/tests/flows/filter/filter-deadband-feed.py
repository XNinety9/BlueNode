import asyncio

MSGS = [{'payload': 20.0}, {'payload': 20.2}, {'payload': 20.6}, {'payload': 20.4}, {'payload': 21.2}]
WAIT, GAP = 0.0, 0.0


async def on_message(msg, send):
    """Sends the messages of this test one after the other."""
    if WAIT:
        await asyncio.sleep(WAIT)
    for i, m in enumerate(MSGS):
        if i and GAP:
            await asyncio.sleep(GAP)
        await send(dict(m))
