# drone_simulator.py (упрощённая версия)
import paho.mqtt.client as mqtt
import pandas as pd
import json, time, random

# Загрузка данных (используйте сохранённые X_test или CSV)
# Предполагается, что данные уже стандартизированы, или отправляйте сырые значения, а сервер выполнит scaler.transform
df_test = pd.read_csv("your_test_features.csv")

client = mqtt.Client()
client.connect("localhost", 1883, 60)

while True:
    row = df_test.sample(1).iloc[0].to_dict()
    payload = {
        "sensor_id": 1,
        "timestamp": time.time(),
        **row  # Содержит CO(GT), NOx(GT) и другие признаки
    }
    client.publish("drone/telemetry", json.dumps(payload))
    time.sleep(1)