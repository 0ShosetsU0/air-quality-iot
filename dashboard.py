import streamlit as st
import pandas as pd
import plotly.express as px
import requests
import time
from datetime import datetime

# --- Настройки страницы ---
st.set_page_config(page_title="Мониторинг воздуха", page_icon="🌍", layout="wide")
st.title("🌍 Мониторинг качества воздуха в реальном времени")

# URL вашего FastAPI сервера
API_URL = "http://127.0.0.1:8000"


# Функция для получения данных с сервера
def fetch_data(endpoint, limit=50):
    try:
        response = requests.get(f"{API_URL}/{endpoint}?limit={limit}", timeout=2)
        if response.status_code == 200:
            return response.json()
    except requests.exceptions.RequestException:
        pass
    return []


# --- Основной цикл обновления ---
# Streamlit не умеет обновлять данные сам, поэтому используем костыль с перезапуском
placeholder = st.empty()

while True:
    readings = fetch_data("readings", limit=50)
    events = fetch_data("events", limit=10)

    with placeholder.container():
        if not readings:
            st.warning("Нет данных от дрона. Убедитесь, что симулятор запущен.")
            time.sleep(2)
            continue

        df = pd.DataFrame(readings)
        df['time'] = pd.to_datetime(df['time'])
        df = df.sort_values('time')

        # Последнее показание
        latest = df.iloc[-1]

        # Получаем класс загрязнения (в БД он не пишется в sensor_readings,
        # поэтому смотрим на наличие свежих событий)
        # Если есть свежее событие (за последние 5 секунд) - значит ОПАСНО
        is_danger = False
        if events:
            last_event_time = pd.to_datetime(events[0]['time'])
            if (datetime.now(last_event_time.tzinfo) - last_event_time).total_seconds() < 5:
                is_danger = True

        # --- Верхняя панель (Метрики) ---
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("CO (угарный газ)", f"{latest['co']:.2f}" if pd.notnull(latest['co']) else "N/A")
        col2.metric("NOx (оксиды азота)", f"{latest['nox']:.2f}" if pd.notnull(latest['nox']) else "N/A")
        col3.metric("Температура", f"{latest['temperature']:.1f} °C" if pd.notnull(latest['temperature']) else "N/A")
        col4.metric("Влажность", f"{latest['humidity']:.1f} %" if pd.notnull(latest['humidity']) else "N/A")

        # --- Индикатор опасности ---
        if is_danger:
            st.error("🚨 **ВНИМАНИЕ! ОБНАРУЖЕНА ВЫСОКАЯ КОНЦЕНТРАЦИЯ ЗАГРЯЗНИТЕЛЯ!** 🚨")
        else:
            st.success("✅ Воздух в норме. Опасных концентраций не обнаружено.")

        st.markdown("---")

        # --- Графики ---
        col_chart1, col_chart2 = st.columns(2)

        with col_chart1:
            st.subheader("Концентрация CO и NOx")
            fig_gas = px.line(df, x='time', y=['co', 'nox'],
                              labels={'value': 'Концентрация', 'variable': 'Газ', 'time': 'Время'},
                              color_discrete_sequence=['#FF4B4B', '#1f77b4'])
            fig_gas.update_layout(height=300, margin=dict(l=0, r=0, t=0, b=0))
            st.plotly_chart(fig_gas, use_container_width=True)

        with col_chart2:
            st.subheader("Температура и Влажность")
            fig_weather = px.line(df, x='time', y=['temperature', 'humidity'],
                                  labels={'value': 'Значение', 'variable': 'Параметр', 'time': 'Время'},
                                  color_discrete_sequence=['#ff7f0e', '#2ca02c'])
            fig_weather.update_layout(height=300, margin=dict(l=0, r=0, t=0, b=0))
            st.plotly_chart(fig_weather, use_container_width=True)

        # --- Лента событий ---
        st.subheader("🚨 Последние предупреждения")
        if events:
            for ev in events:
                ev_time = pd.to_datetime(ev['time']).strftime('%H:%M:%S')
                st.error(f"[{ev_time}] Датчик {ev['sensor_id']}: {ev['message']}")
        else:
            st.info("Событий пока нет.")

    time.sleep(2)  # Обновление каждые 2 секунды