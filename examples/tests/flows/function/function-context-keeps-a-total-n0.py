def on_message(msg, send):
    total = context.get('total', 0) + msg['payload']
    context.set('total', total)
    msg['payload'] = total
    return msg
