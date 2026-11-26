def on_message(msg, send):
    msg['payload'] = global_.get('node-tests')
    global_.delete('node-tests')
    return msg
