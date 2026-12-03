import sys
import subprocess

# Install xgboost before any imports that depend on it
subprocess.check_call([sys.executable, "-m", "pip", "install", "xgboost==1.7.6"])

import json
import os
import tarfile

import joblib
import pandas as pd
from sklearn.metrics import r2_score, mean_squared_error

BASE = "/opt/ml/processing"

# Unpack and load the model
with tarfile.open(f"{BASE}/model/model.tar.gz") as tar:
    tar.extractall("model")

model = joblib.load("model/model.joblib")

# Score it on the test set (label = first column, no header)
test = pd.read_csv(f"{BASE}/test/test.csv", header=None)
X_test, y_test = test.drop(columns=0), test[0]
pred = model.predict(X_test)
# proba = model.predict_proba(X_test)[:, 1]

report = {
    "regression_metrics": {
        "r2": {"value": r2_score(y_test, pred), "standard_deviation": "NaN"},
        "mse": {"value": mean_squared_error(y_test, pred), "standard_deviation": "NaN"},
    }
}

os.makedirs(f"{BASE}/evaluation", exist_ok=True)

with open(f"{BASE}/evaluation/evaluation.json", "w") as f:
    json.dump(report, f, indent=2)

print(report)
