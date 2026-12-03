import glob
import os

import joblib
import pandas as pd

from sklearn.preprocessing import RobustScaler, OneHotEncoder, FunctionTransformer
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
import numpy as np


BASE = "/opt/ml/processing"

df = pd.read_csv(glob.glob(f"{BASE}/input/*.csv")[0])
CATEGORICAL = ['Main Location', 'Sub Location / Street']
NUMERIC = ['Size', 'Bedrooms', 'Bathrooms']
X, y = df[NUMERIC + CATEGORICAL], df['Price']

# Split first, then fit the preprocessor on train only (no data leakage)
X_rest, X_test, y_rest, y_test = train_test_split(X, y, test_size=0.15, random_state=42)
X_train, X_val, y_train, y_val = train_test_split(X_rest, y_rest, test_size=0.15 / 0.85, random_state=42)

log_function = FunctionTransformer(np.log1p)

num_pipeline = Pipeline([
    ('log', log_function),
    ('robust_scaler', RobustScaler())
])

cat_pipeline = Pipeline([
    ('one_hot_encoder', OneHotEncoder(handle_unknown='ignore', sparse_output=False))
])

preprocessor = ColumnTransformer(
    [
        ('num', num_pipeline, NUMERIC),
        ("cat", cat_pipeline, CATEGORICAL),
    ],
    sparse_threshold=0,
)


def save(name, labels, features):
    os.makedirs(f"{BASE}/{name}", exist_ok=True)
    data = pd.concat([labels.reset_index(drop=True), pd.DataFrame(features)], axis=1)
    data.to_csv(f"{BASE}/{name}/{name}.csv", header=False, index=False)   # label first, no header


save("train", y_train, preprocessor.fit_transform(X_train))
save("validation", y_val, preprocessor.transform(X_val))
save("test", y_test, preprocessor.transform(X_test))

# Save the fitted preprocessor: it is needed again at inference time
os.makedirs(f"{BASE}/processor", exist_ok=True)
joblib.dump(preprocessor, f"{BASE}/processor/preprocessor.joblib")
print("train / validation / test:", len(X_train), len(X_val), len(X_test))
