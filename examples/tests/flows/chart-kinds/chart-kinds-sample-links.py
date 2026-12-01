def on_message(msg, send):
    return {"payload": [{"from": "Solar", "to": "House", "value": 3.2}, {"from": "Solar", "to": "Battery", "value": 1.4},
                        {"from": "Grid", "to": "House", "value": 1.1}, {"from": "Battery", "to": "House", "value": 0.6},
                        {"from": "House", "to": "Heating", "value": 2.3}, {"from": "House", "to": "Appliances", "value": 2.6}]}
