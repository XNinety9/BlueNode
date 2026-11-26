def on_message(msg, send):
    return msg if msg['payload'] % 2 == 0 else None
