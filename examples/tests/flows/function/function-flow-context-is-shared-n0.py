def on_message(msg, send):
    flow.set('shared', msg['payload'] * 10)
    return msg
