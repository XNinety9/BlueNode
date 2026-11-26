def on_message(msg, send):
    msg['payload'] = msg['payload'] * 2
    return msg
