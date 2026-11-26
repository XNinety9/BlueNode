def on_message(msg, send):
    msg["_out"] = 0
    return msg
