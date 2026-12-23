"""MQTT-клиент: подписка на telemetry и вызов async-обработчика."""

import os
import json
import asyncio
import logging
import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "drone/telemetry")
MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "air-quality-backend")


class MQTTSubscriber:
    def __init__(self, on_message_async) -> None:
        """
        on_message_async: async-функция(payload: dict) — обработчик.
        """
        self.on_message_async = on_message_async
        self.loop: asyncio.AbstractEventLoop | None = None
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=MQTT_CLIENT_ID,
        )
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            logger.info("MQTT подключён к %s:%s", MQTT_BROKER, MQTT_PORT)
            client.subscribe(MQTT_TOPIC)
            logger.info("Подписка на топик: %s", MQTT_TOPIC)
        else:
            logger.error("MQTT connect failed: %s", reason_code)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        logger.warning("MQTT отключён: %s", reason_code)

    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            logger.exception("Не удалось распарсить MQTT-payload")
            return

        if self.loop is None:
            logger.error("Event loop не задан")
            return

        # Перебрасываем обработку в основной asyncio-loop
        asyncio.run_coroutine_threadsafe(
            self.on_message_async(payload), self.loop
        )

    def start(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        self.client.loop_start()
        logger.info("MQTT-клиент запущен")

    def stop(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()
        logger.info("MQTT-клиент остановлен")