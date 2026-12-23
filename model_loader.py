import os
import logging
import numpy as np
import joblib
import tensorflow as tf
from dotenv import load_dotenv
import zipfile
import json
import tempfile

load_dotenv()
logger = logging.getLogger(__name__)

MODEL_PATH = os.getenv("MODEL_PATH", "air_quality_classifier.keras")
SCALER_PATH = os.getenv("SCALER_PATH", "air_quality_scaler.pkl")

FEATURE_COLS = [
    "CO(GT)", "PT08.S1(CO)", "NMHC(GT)", "C6H6(GT)", "PT08.S2(NMHC)",
    "NOx(GT)", "PT08.S3(NOx)", "PT08.S4(NO2)", "PT08.S5(O3)", "T", "RH", "AH"
]
CLASS_LABELS = ["Низкий", "Средний", "Высокий"]

class AirQualityModel:
    def __init__(self) -> None:
        self.model = None
        self.scaler = None

    def load(self) -> None:
        if not os.path.exists(MODEL_PATH):
            raise FileNotFoundError(f"Не найден файл модели: {MODEL_PATH}")
        if not os.path.exists(SCALER_PATH):
            raise FileNotFoundError(f"Не найден файл скейлера: {SCALER_PATH}")

        logger.info("Загрузка скейлера: %s", SCALER_PATH)
        self.scaler = joblib.load(SCALER_PATH)

        logger.info("Загрузка модели: %s", MODEL_PATH)
        try:
            self.model = tf.keras.models.load_model(MODEL_PATH)
        except Exception as e:
            logger.warning(f"Стандартная загрузка не удалась ({e}). Применяем глубокий патч...")

            with tempfile.TemporaryDirectory() as tmpdir:
                with zipfile.ZipFile(MODEL_PATH, 'r') as zip_ref:
                    zip_ref.extractall(tmpdir)

                config_path = os.path.join(tmpdir, "config.json")
                with open(config_path, "r", encoding="utf-8") as f:
                    config = json.load(f)

                def clean_config(obj):
                    if isinstance(obj, dict):
                        for key in [
                            "quantization_config",
                            "optional",
                            "shared_object_id",
                            "input_axes",
                            "output_axes",
                        ]:
                            obj.pop(key, None)

                        if "batch_shape" in obj:
                            obj["batch_input_shape"] = obj.pop("batch_shape")

                        if isinstance(obj.get("dtype"), dict) and obj["dtype"].get("class_name") == "DTypePolicy":
                            obj["dtype"] = obj["dtype"].get("config", {}).get("name", "float32")

                        for key, value in obj.items():
                            clean_config(value)
                    elif isinstance(obj, list):
                        for item in obj:
                            clean_config(item)

                clean_config(config)

                with open(config_path, "w", encoding="utf-8") as f:
                    json.dump(config, f)

                # ВАЖНО: расширение временного файла должно быть .keras
                patched_path = MODEL_PATH.replace(".keras", ".patched.keras")
                with zipfile.ZipFile(patched_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    for root, _, files in os.walk(tmpdir):
                        for file in files:
                            full_path = os.path.join(root, file)
                            arcname = os.path.relpath(full_path, tmpdir)
                            zipf.write(full_path, arcname)

                try:
                    self.model = tf.keras.models.load_model(patched_path)
                    logger.info("Модель успешно загружена после глубокого патча!")
                finally:
                    if os.path.exists(patched_path):
                        os.remove(patched_path)

        logger.info("Модель готова. Вход: %s признаков", len(FEATURE_COLS))

model_holder = AirQualityModel()