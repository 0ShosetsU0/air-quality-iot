-- 1. Активация расширения TimescaleDB
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- 2. Таблица для сырых показаний датчиков (будет преобразована в hypertable)
CREATE TABLE sensor_readings (
    time        TIMESTAMPTZ       NOT NULL,
    sensor_id   INT               NOT NULL,
    co          DOUBLE PRECISION,
    nox         DOUBLE PRECISION,
    temperature DOUBLE PRECISION,
    humidity    DOUBLE PRECISION
);

-- 3. Преобразование в hypertable с автоматическим партиционированием по времени
--    Для начала достаточно простого вызова, размер чанка по умолчанию (7 дней)
SELECT create_hypertable('sensor_readings', 'time');

-- 4. Индекс для ускорения запросов по конкретному датчику за период
CREATE INDEX idx_sensor_readings_sensor_time
    ON sensor_readings (sensor_id, time DESC);

-- 5. Таблица для хранения предупреждений, сгенерированных ML-моделью
CREATE TABLE events (
    time      TIMESTAMPTZ NOT NULL,
    sensor_id INT         NOT NULL,
    level     INT         NOT NULL,      -- 0: чисто, 1: средне, 2: опасно
    message   TEXT,
    PRIMARY KEY (time, sensor_id)
);

-- 6. (Опционально) Индекс для быстрой выборки последних событий
CREATE INDEX idx_events_time ON events (time DESC);