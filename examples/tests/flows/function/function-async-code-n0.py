import asyncio


async def on_message(msg, send):
    await asyncio.sleep(0.05)
    msg['payload'] = 'later'
    return msg
