EXPECTED = [{'room': 'kitchen', 'temp': 21}, {'room': 'bedroom', 'temp': 19.5}]


def on_message(msg, send):
    got = msg.get("payload")
    ok = got == EXPECTED
    node.status("green" if ok else "red", "as expected" if ok else f"got {got!r}"[:80])
    return {"payload": got, "ok": ok, "expected": EXPECTED, "topic": 'CSV text to rows'}
