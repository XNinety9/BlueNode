def on_message(msg, send):
    ok = msg.get("ok") is False
    node.status("green" if ok else "red", "as expected" if ok else f"ok = {msg.get('ok')!r}")
    return {"payload": msg.get("payload"), "ok": ok, "topic": 'Ping a dead address times out'}
