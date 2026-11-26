def on_message(msg, send):
    msg['payload'] = {'got': msg['payload']}
    return msg
