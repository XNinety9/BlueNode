def on_message(msg, send):
    global_.set('node-tests', 'everywhere')
    return msg
