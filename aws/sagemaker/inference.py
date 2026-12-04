import sys
import subprocess

# Install xgboost before any imports that depend on it
subprocess.check_call([sys.executable, "-m", "pip", "install", "--user", "xgboost==1.7.6"])
import json
import os

import joblib
import numpy as np
import pandas as pd


def model_fn(model_dir):
    """Load the preprocessor and the model (called once when the endpoint starts)."""
    preprocessor = joblib.load(os.path.join(model_dir, "preprocessor.joblib"))
    model = joblib.load(os.path.join(model_dir, "model.joblib"))
    return preprocessor, model


def input_fn(request_body, request_content_type):
    """JSON request (one passenger or a list of passengers) -> DataFrame of RAW rows."""
    data = json.loads(request_body)
    rows = pd.DataFrame(data if isinstance(data, list) else [data])
    return rows.replace({None: np.nan})              # JSON null -> NaN (the preprocessor fills it)


def predict_fn(raw_rows, artifacts):
    preprocessor, model = artifacts
    print("raw_rows columns:", raw_rows.columns.tolist(), flush=True)  # ← Add this line
    print("raw_rows shape:", raw_rows.shape, flush=True)
    columns = list(preprocessor.feature_names_in_)
    features = preprocessor.transform(raw_rows[columns])
    return model.predict(features)


def output_fn(price, accept):
    """price -> JSON response."""
    if isinstance(price, (np.ndarray, list)):
        clean_price = float(price[0])
    else:
        clean_price = float(price)
    result = [{"price": clean_price}]
    return json.dumps(result)
