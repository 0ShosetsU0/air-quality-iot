"""FastAPI-сервис: MQTT → инференс → TimescaleDB → WebSocket."""

import os
import json
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from dotenv import load_dotenv

import db
from db import insert_raw_measurements, insert_incident, fetch_recent_readings, fetch_recent_events, utcnow,fetch_latest_readings,fetch_latest_incidents
from model_loader import model_holder, CLASS_LABELS
from mqtt_client import MQTTSubscriber

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")

ALERT_LEVEL = int(os.getenv("ALERT_LEVEL", "2"))

# --- Менеджер WebSocket-подключений ---
class ConnectionManager:
    def __init__(self) -> None:
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.append(ws)
        logger.info("WebSocket подключён (всего: %d)", len(self.active))

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self.active:
            self.active.remove(ws)
        logger.info("WebSocket отключён (всего: %d)", len(self.active))

    async def broadcast(self, message: dict) -> None:
        dead: list[WebSocket] = []
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


manager = ConnectionManager()


# --- Обработчик MQTT-сообщения ---
async def handle_telemetry(payload: dict) -> None:
    try:
        sensor_id = int(payload.get("sensor_id", 1))
        ts = utcnow()

        # 1. Инференс
        cls, confidence, proba = model_holder.predict(payload)

        logger.info(
            "Датчик %s: класс=%s (%s), уверенность=%.3f",
            sensor_id, cls, CLASS_LABELS[cls], confidence,
        )

        # 2. Запись сырых данных
        await insert_raw_measurements(ts, sensor_id, payload)

        # 3. Запись инцидента, если класс 2
        if cls >= ALERT_LEVEL:
            message = f"Высокая концентрация (класс {CLASS_LABELS[cls]})"
            await insert_incident(ts=ts, sensor_id=sensor_id, level=cls, message=message)

            # Отправка в WebSocket (оставляем как было)
            await manager.broadcast({
                "type": "alert",
                "time": ts.isoformat(),
                "sensor_id": sensor_id,
                "level": cls,
                "label": CLASS_LABELS[cls],
                "message": message,
            })

        # Регулярный пуш данных в UI (для графиков)
        await manager.broadcast({
            "type": "reading",
            "time": ts.isoformat(),
            "sensor_id": sensor_id,
            "co": payload.get("CO(GT)"),
            "nox": payload.get("NOx(GT)"),
            "temperature": payload.get("T"),
            "humidity": payload.get("RH"),
            "level": cls,
            "label": CLASS_LABELS[cls],
        })

    except Exception:
        logger.exception("Ошибка обработки telemetry")

def _safe_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


# --- Lifespan: инициализация/остановка ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Старт приложения")
    await db.init_pool()
    logger.info("Пул БД создан")

    model_holder.load()

    loop = asyncio.get_running_loop()
    subscriber = MQTTSubscriber(on_message_async=handle_telemetry)
    subscriber.start(loop)

    app.state.subscriber = subscriber

    try:
        yield
    finally:
        logger.info("Остановка приложения")
        subscriber.stop()
        await db.close_pool()


app = FastAPI(title="Air Quality IoT Backend", lifespan=lifespan)


# --- REST-эндпоинты для дашборда ---
@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/readings")
async def get_readings(limit: int = 100) -> list[dict]:
    return await fetch_recent_readings(limit)


@app.get("/events")
async def get_events(limit: int = 20) -> list[dict]:
    return await fetch_recent_events(limit)


# --- WebSocket ---
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        while True:
            # Держим соединение; клиент может присылать ping-и
            await ws.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)

@app.get("/readings")
async def get_readings(limit: int = 50):
    return await db.fetch_latest_readings(limit)

@app.get("/events")
async def get_events(limit: int = 10):
    return await db.fetch_latest_incidents(limit)