def on_message(msg, send):
    if msg['payload'] % 2:
        raise ValueError(f"odd: {msg['payload']}")
    return msg
