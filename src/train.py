print("TRAIN SCRIPT STARTED", flush=True)

import os
import shutil

import joblib
import pandas as pd
from xgboost import XGBRegressor
from sklearn.metrics import mean_squared_error, r2_score


train_dir = os.environ["SM_CHANNEL_TRAIN"]
validation_dir = os.environ["SM_CHANNEL_VALIDATION"]
processor_dir = os.environ["SM_CHANNEL_PROCESSOR"]
model_dir = os.environ["SM_MODEL_DIR"]

print("TRAIN DIR:", train_dir, os.listdir(train_dir))
print("VALIDATION DIR:", validation_dir, os.listdir(validation_dir))
print("PROCESSOR DIR:", processor_dir, os.listdir(processor_dir))

# Load data (label = first column, no header)

train = pd.read_csv(f"{train_dir}/train.csv", header=None)
validation = pd.read_csv(f"{validation_dir}/validation.csv", header=None)
X_train, y_train = train.drop(columns=0), train[0]
X_val, y_val = validation.drop(columns=0), validation[0]

# Train the Random Forest and check it on the validation set
xgb_config = {
    'n_estimators': 800,
}
model = XGBRegressor(**xgb_config, random_state=42)
model.fit(X_train, y_train)
print("validation mse:", round(mean_squared_error(y_val, model.predict(X_val)), 4))
print("validation r2:", round(r2_score(y_val, model.predict(X_val)), 4))

# Everything saved in SM_MODEL_DIR is uploaded to S3 as model.tar.gz
joblib.dump(model, f"{model_dir}/model.joblib")
shutil.copy(f"{processor_dir}/preprocessor.joblib", model_dir)    # ship the preprocessor with the model
