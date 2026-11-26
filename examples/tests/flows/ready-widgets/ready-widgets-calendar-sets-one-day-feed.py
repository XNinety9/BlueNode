import asyncio

MSGS = [{'topic': '2026-07-14', 'payload': 'Fireworks'}, {'topic': '2026-07-15', 'payload': ['Rest', 'Tidy up']}]
WAIT, GAP = 0.0, 0.0


async def on_message(msg, send):
    """Sends the messages of this test one after the other."""
    if WAIT:
        await asyncio.sleep(WAIT)
    for i, m in enumerate(MSGS):
        if i and GAP:
            await asyncio.sleep(GAP)
        await send(dict(m))
