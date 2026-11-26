def on_start():
    context.set('ready', 'yes')


def on_message(msg, send):
    msg['payload'] = context.get('ready')
    return msg
