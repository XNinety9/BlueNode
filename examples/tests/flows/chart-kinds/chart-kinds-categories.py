def on_message(msg, send):
    return {"payload": {"Heating": {"Mon": 12, "Tue": 9, "Wed": 14, "Thu": 7, "Fri": 10},
                        "Water": {"Mon": 4, "Tue": 6, "Wed": 3, "Thu": 5, "Fri": 8}}}
