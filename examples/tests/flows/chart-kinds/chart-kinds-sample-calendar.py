import datetime, math


def on_message(msg, send):
    today = datetime.date.today()
    return {"payload": {(today - datetime.timedelta(days=i)).isoformat(): round(8 + 4 * math.cos(i / 9) + (i % 7 > 4) * 3, 1)
                        for i in range(120)}}
