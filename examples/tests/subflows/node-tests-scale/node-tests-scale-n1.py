def on_message(msg, send):
    msg['payload'] = msg['payload'] * float(env['factor'])
    return msg
