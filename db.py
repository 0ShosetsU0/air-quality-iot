"""Асинхронный слой работы с TimescaleDB (asyncpg)."""

import os
import asyncpg
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://ecos:ecos_password@localhost:5432/air_quality")

_pool: asyncpg.Pool | None = None


async def init_pool() -> None:
    """Создать пул подключений. Вызывается при старте приложения."""
    global _pool
    _pool = await asyncpg.create_pool(
        dsn=DATABASE_URL,
        min_size=2,
        max_size=10,
        command_timeout=10,
    )


async def close_pool() -> None:
    """Закрыть пул при остановке приложения."""
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("Пул БД не инициализирован. Вызовите init_pool() при старте.")
    return _pool


async def insert_raw_measurements(
        ts: datetime,
        sensor_id: int,
        data: dict
) -> None:
    """
    Записывает данные от дрона в таблицу syrye_izmereniya.
    data: словарь вида {"CO(GT)": 2.5, "NOx(GT)": 120.0, "T": 22.5, "RH": 45.0}
    """
    pool = get_pool()

    # Сопоставление ключей из ML-модели с названиями параметров в БД
    mapping = {
        "CO(GT)": ("CO", "мг/м3"),
        "NOx(GT)": ("NOx", "мкг/м3"),
        "T": ("Температура", "°C"),
        "RH": ("Влажность", "%"),
        # Добавьте другие, если нужно
    }

    async with pool.acquire() as conn:
        async with conn.transaction():
            for key, (param_name, unit) in mapping.items():
                if key in data and data[key] is not None:
                    await conn.execute(
                        """
                        INSERT INTO syrye_izmereniya 
                        (id_ustroystva, vremya_zamera, parametr, znachenie, edinitsa_izmereniya)
                        VALUES ($1, $2, $3, $4, $5)
                        """,
                        sensor_id, ts, param_name, float(data[key]), unit
                    )


async def insert_incident(
        ts: datetime,
        sensor_id: int,
        level: int,
        message: str,
) -> None:
    """Записывает инцидент в intsidenty_zagryazneniya."""
    pool = get_pool()

    # В новой БД инцидент привязан к анализу.
    # Создадим фиктивный анализ, если его нет, или используем ID=1 для теста.
    # В реальном проекте сначала нужно создать запись в obrabotka_i_analiz.

    async with pool.acquire() as conn:
        # 1. Сначала создаем запись об анализе (если нужно)
        analysis_id = await conn.fetchval(
            """
            INSERT INTO obrabotka_i_analiz 
            (id_ustroystva, vremya_analiza, uroven_obrabotki, metod_analiza, tochnost_algoritma)
            VALUES ($1, $2, 'Облачная', 'Нейросеть', 95.0)
            RETURNING id_analiza
            """,
            sensor_id, ts
        )

        # 2. Создаем сам инцидент
        # Пост мониторинга берем ID=1 (для теста)
        await conn.execute(
            """
            INSERT INTO intsidenty_zagryazneniya 
            (id_posta, id_analiza, vremya_obnaruzheniya, tip_zagryazneniya, uroven_zagryazneniya)
            VALUES (1, $1, $2, $3, $4)
            """,
            analysis_id, ts, "Химическое", str(level)
        )

async def fetch_recent_readings(limit: int = 100) -> list[dict]:
    """Последние N показаний (для дашборда)."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT time, sensor_id, co, nox, temperature, humidity
            FROM sensor_readings
            ORDER BY time DESC
            LIMIT $1
            """,
            limit,
        )
    return [dict(r) for r in rows]


async def fetch_recent_events(limit: int = 20) -> list[dict]:
    """Последние N событий (для дашборда)."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT time, sensor_id, level, message
            FROM events
            ORDER BY time DESC
            LIMIT $1
            """,
            limit,
        )
    return [dict(r) for r in rows]


def utcnow() -> datetime:
    return datetime.now(timezone.utc)

async def fetch_latest_readings(limit: int = 50) -> list[dict]:
    """Возвращает последние измерения в "широком" формате (для графиков)."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT 
                vremya_zamera as time,
                max(CASE WHEN parametr = 'CO' THEN znachenie END) as co,
                max(CASE WHEN parametr = 'NOx' THEN znachenie END) as nox,
                max(CASE WHEN parametr = 'Температура' THEN znachenie END) as temperature,
                max(CASE WHEN parametr = 'Влажность' THEN znachenie END) as humidity
            FROM syrye_izmereniya
            GROUP BY vremya_zamera
            ORDER BY vremya_zamera DESC
            LIMIT $1
            """,
            limit,
        )
    return [dict(r) for r in rows]

async def fetch_latest_incidents(limit: int = 10) -> list[dict]:
    """Возвращает последние инциденты."""
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT 
                vremya_obnaruzheniya as time,
                id_posta as sensor_id,
                uroven_zagryazneniya as level,
                tip_zagryazneniya as message
            FROM intsidenty_zagryazneniya
            ORDER BY vremya_obnaruzheniya DESC
            LIMIT $1
            """,
            limit,
        )
    return [dict(r) for r in rows]