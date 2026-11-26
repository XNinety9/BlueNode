def on_message(msg, send):
    msg['payload'] = env['GREETING']
    return msg
