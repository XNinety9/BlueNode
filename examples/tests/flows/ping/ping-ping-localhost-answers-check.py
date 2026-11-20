def on_message(msg, send):
    ok = msg.get("ok") is True
    node.status("green" if ok else "red", "as expected" if ok else f"ok = {msg.get('ok')!r}")
    return {"payload": msg.get("payload"), "ok": ok, "topic": 'Ping localhost answers'}
