def on_message(msg, send):
    msg['payload'] *= 2
    return msg
