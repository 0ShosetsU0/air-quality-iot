import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import tensorflow as tf
from tensorflow.keras import layers, models
import warnings

warnings.filterwarnings('ignore')

# ==========================================
# 1. ЗАГРУЗКА ДАННЫХ (через ucimlrepo)
# ==========================================
from ucimlrepo import fetch_ucirepo

# Загружаем датасет (ID=360)
air_quality = fetch_ucirepo(id=360)

# Получаем признаки (X) и целевую переменную (y)
X_raw = air_quality.data.features
y_raw = air_quality.data.targets

# Объединяем в один DataFrame для удобства обработки
df = pd.concat([X_raw, y_raw], axis=1)
print("Исходный размер датасета:", df.shape)
print(df.head())

# ==========================================
# 2. ПРЕДОБРАБОТКА И СОЗДАНИЕ КЛАССОВ
# ==========================================
# Удаляем столбцы с датой и временем, так как мы пока не делаем временные признаки
cols_to_drop = ['Date', 'Time']
df = df.drop(columns=[c for c in cols_to_drop if c in df.columns])

# В этом датасете целевая переменная - это 'NO2(GT)' (концентрация диоксида азота)
target_col = 'NO2(GT)'

# Разбиваем концентрацию NO2 на 3 класса по квантилям (33% и 66%)
q33 = np.percentile(df[target_col], 33)
q66 = np.percentile(df[target_col], 66)


def classify_no2(value):
    if value <= q33:
        return 0  # Низкий
    elif value <= q66:
        return 1  # Средний
    else:
        return 2  # Высокий


df['Pollution_Class'] = df[target_col].apply(classify_no2)

# Признаки: все числовые колонки, КРОМЕ самой целевой переменной и нашего нового класса
feature_cols = [c for c in df.columns if c not in [target_col, 'Pollution_Class']]

X = df[feature_cols].values
y = df['Pollution_Class'].values

# ==========================================
# 3. РАЗДЕЛЕНИЕ И МАСШТАБИРОВАНИЕ
# ==========================================
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# ==========================================
# 4. СОЗДАНИЕ И ОБУЧЕНИЕ НЕЙРОННОЙ СЕТИ (MLP)
# ==========================================
model = models.Sequential([
    layers.Input(shape=(X_train_scaled.shape[1],)),
    layers.Dense(64, activation='relu'),
    layers.Dropout(0.3),
    layers.Dense(32, activation='relu'),
    layers.Dropout(0.3),
    layers.Dense(16, activation='relu'),
    layers.Dense(3, activation='softmax')  # 3 класса
])

model.compile(
    optimizer='adam',
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

# Early stopping, чтобы модель не переобучалась
early_stop = tf.keras.callbacks.EarlyStopping(
    monitor='val_loss', patience=10, restore_best_weights=True
)

print("\nНачинаем обучение модели...")
history = model.fit(
    X_train_scaled, y_train,
    epochs=100,
    batch_size=32,
    validation_split=0.2,
    callbacks=[early_stop],
    verbose=1
)

# ==========================================
# 5. ОЦЕНКА КАЧЕСТВА
# ==========================================
y_pred_proba = model.predict(X_test_scaled)
y_pred = np.argmax(y_pred_proba, axis=1)

print("\nAccuracy:", accuracy_score(y_test, y_pred))
print("\nClassification Report:")
print(classification_report(y_test, y_pred, target_names=['Низкий', 'Средний', 'Высокий']))

# Построение матрицы ошибок
cm = confusion_matrix(y_test, y_pred)
plt.figure(figsize=(6, 5))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
            xticklabels=['Низкий', 'Средний', 'Высокий'],
            yticklabels=['Низкий', 'Средний', 'Высокий'])
plt.xlabel('Предсказано')
plt.ylabel('Истинно')
plt.title('Матрица ошибок')
plt.tight_layout()
plt.show()

# ==========================================
# 6. СОХРАНЕНИЕ МОДЕЛИ И СКЕЙЛЕРА
# ==========================================
import joblib

model.save('air_quality_classifier.keras')
joblib.dump(scaler, 'air_quality_scaler.pkl')
print("Модель и скейлер успешно сохранены в папку с проектом.")

#======================Функция для предсказания на новых данных=======================

"""def predict_pollution(new_features_df):
    
    #new_features_df: DataFrame с теми же колонками, что и feature_cols
    
    # Загрузка
    loaded_model = tf.keras.models.load_model('air_quality_classifier.keras')
    loaded_scaler = joblib.load('air_quality_scaler.pkl')

    X_new = new_features_df[feature_cols].values
    X_new_scaled = loaded_scaler.transform(X_new)

    proba = loaded_model.predict(X_new_scaled)
    classes = np.argmax(proba, axis=1)
    labels = ['Низкий', 'Средний', 'Высокий']

    return [labels[c] for c in classes], proba


# Пример использования (на первых 5 строках теста)
sample = pd.DataFrame(X_test[:5], columns=feature_cols)
preds, probs = predict_pollution(sample)
print("Пример предсказаний:", preds)"""