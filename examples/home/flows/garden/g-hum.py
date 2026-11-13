def on_message(msg, send):
    humidity = msg["payload"]["current"]["relative_humidity_2m"]
    node.status("blue", f"humidity {humidity}%")
    msg["payload"] = "ON" if humidity < 45 else "OFF"
    return msg
