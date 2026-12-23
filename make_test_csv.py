import pandas as pd
import numpy as np
from ucimlrepo import fetch_ucirepo

# Загружаем датасет UCI Air Quality
air_quality = fetch_ucirepo(id=360)
X = air_quality.data.features
y = air_quality.data.targets

df = pd.concat([X, y], axis=1)

# Удаляем Date/Time, как при обучении
df = df.drop(columns=[c for c in ['Date', 'Time'] if c in df.columns])

# Цель — NO2(GT), разбиваем на классы (как в обучении)
target_col = 'NO2(GT)'
q33 = np.percentile(df[target_col], 33)
q66 = np.percentile(df[target_col], 66)

def classify(v):
    if v <= q33: return 0
    elif v <= q66: return 1
    else: return 2

df['Pollution_Class'] = df[target_col].apply(classify)

# Оставляем только признаки (12 колонок), без NO2(GT) и без класса
feature_cols = [
    "CO(GT)", "PT08.S1(CO)", "NMHC(GT)", "C6H6(GT)", "PT08.S2(NMHC)",
    "NOx(GT)", "PT08.S3(NOx)", "PT08.S4(NO2)", "PT08.S5(O3)", "T", "RH", "AH"
]

df[feature_cols].to_csv("your_test_features.csv", index=False)
print("Файл your_test_features.csv создан:", df[feature_cols].shape)