def on_message(msg, send):
    msg['payload'] = flow.get('shared')
    return msg
