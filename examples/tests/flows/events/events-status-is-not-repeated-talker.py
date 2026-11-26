def on_message(msg, send):
    node.status('blue', 'hi' if msg['payload'] < 3 else 'bye')
