# Egyptian Real Estate Price Prediction

This project estimates an apartment's listing price in Egypt from its size, number of bedrooms and bathrooms, and location. The goal is to give buyers an initial reference price and help sellers assess listings for prospective customers. The current application returns a price estimate; it does not yet search listings or recommend apartments.

The modeling workflow uses Amazon SageMaker for preprocessing, training, evaluation, and model registration. A real-time SageMaker endpoint serves predictions through AWS Lambda and API Gateway, with a small Flask web application as the user-facing client.

## Architecture

```mermaid
flowchart LR
	CSV[Cleaned Aqarmap CSV] --> S3[S3]
	S3 --> PP[SageMaker preprocessing job]
	PP --> TR[SageMaker training job]
	TR --> EV[SageMaker evaluation job]
	EV --> REG[SageMaker Model Registry]
	REG --> EP[SageMaker real-time endpoint]
	UI[Flask web app] --> GW[API Gateway]
	GW --> L[Lambda]
	L --> EP
	EP --> L --> GW --> UI
```

## Model Workflow

The SageMaker pipeline is defined in [`ml-pipeline.ipynb`](ml-pipeline.ipynb) and named `realestate-pipeline`.

1. **Preprocessing:** uploads `aqarmap_cleaned.csv` to S3, splits the records into training, validation, and test sets, and fits a reusable scikit-learn preprocessor on the training set only. Numeric fields are transformed with `log1p` and `RobustScaler`; location fields are one-hot encoded. Unknown location categories are ignored at inference time.
2. **Training:** fits an XGBoost regressor (`XGBRegressor`, 800 estimators) on the processed training set and reports validation mean squared error (MSE) and $R^2$.
3. **Evaluation:** scores the trained model on the held-out test set and writes MSE and $R^2$ to `evaluation.json`.
4. **Registration:** registers the model and its evaluation metrics in the `realestate-model` SageMaker Model Registry group with **PendingManualApproval** status. The endpoint notebook looks for an approved package before deployment.

The data split in `src/preprocess.py` is 70% training, 15% validation, and 15% test, using a fixed random seed. The preprocessor and model are packaged together so inference applies the same transformations used during training.

## Prediction Inputs

Send the following fields using the exact column names and spelling shown:

| Field | Type | Description |
| --- | --- | --- |
| `Size` | number | Apartment size in square meters |
| `Bedrooms` | number | Number of bedrooms |
| `Bathrooms` | number | Number of bathrooms |
| `Main Location` | string | Main area or location |
| `Sub Location / Street` | string | Sub-location, compound, or street |

The target column in the CSV is `Price`. For a direct SageMaker endpoint request, send a JSON object with the five feature fields. The inference handler also accepts a list of objects, though its current response formatter returns the first predicted price only.

## AWS Deployment

The notebooks document the AWS workflow:

- [`ml-pipeline.ipynb`](ml-pipeline.ipynb) uploads the dataset to the SageMaker session's default S3 bucket, creates and runs the preprocessing/training/evaluation pipeline, and registers the model package.
- [`endpoint.ipynb`](endpoint.ipynb) selects an approved model package, prepares the inference artifact, and creates the real-time endpoint named `realestate-realtime` (using an `ml.m5.large` instance in the notebook configuration).
- The deployed request path is **Flask app → API Gateway → Lambda → SageMaker endpoint**. Lambda invokes the endpoint and returns the predicted price to the client.

Run the AWS notebooks in an environment configured with AWS credentials, a SageMaker execution role, and permissions for the required S3 and SageMaker resources. The role and resources must be available in the same AWS region. Model approval is a manual step between running the pipeline and deploying the endpoint. AWS resources, especially a running real-time endpoint, can incur charges; remove them when they are no longer needed.

The notebook uses the SageMaker Python SDK v2 and the `us-east-1` region in its deployment code. Confirm the region, S3 bucket, and model package status in your own AWS account before running it. Notebook outputs may refer to a previous account or deployment and are not a guarantee that those resources are still active.

## Run the Web App

The Flask app runs locally and calls the configured API Gateway URL. It does not load the model locally.

```bash
python -m pip install Flask requests
python app.py
```

Open `http://127.0.0.1:8080` in a browser, enter the apartment details, and select **Predict Price**. The app posts to its `/predict` route, which wraps the submitted fields in a `body` string for the API Gateway/Lambda integration. The Lambda integration should return a JSON response containing `price`; the SageMaker inference handler currently formats predictions as a list such as `[ {"price": 1234567.0} ]`.

The API Gateway invoke URL is currently configured directly in `app.py`. Update it there if deploying a different API stage or gateway. Do not treat the included URL as a reusable endpoint for another AWS account.

## Repository Contents

| Path | Purpose |
| --- | --- |
| `aqarmap_cleaned.csv` | Cleaned apartment listing dataset used by the pipeline |
| `src/preprocess.py` | SageMaker processing script for splitting data and fitting transformations |
| `src/train.py` | SageMaker training entry point for the XGBoost regressor |
| `src/evaluate.py` | Test-set evaluation and metrics report generation |
| `src/requirements.txt` | Pinned Python dependencies for the modeling workflow |
| `inference.py` | SageMaker inference functions for loading artifacts and predicting |
| `app.py` | Flask prediction form and API Gateway client |
| `ml-pipeline.ipynb` | SageMaker pipeline creation and execution |
| `endpoint.ipynb` | Model approval lookup, endpoint deployment, and invocation examples |
| `Real_Estate_Price_Prediction.ipynb` | Exploratory analysis and model experimentation notebook |
| `model_files/`, `model_download/` | Local model/preprocessor artifacts and downloaded model archive |

## Limitations

- Predictions depend on the coverage, freshness, and accuracy of the listings used to train the model. They are estimates, not an appraisal or a guaranteed sale price.
- The model only uses size, bedrooms, bathrooms, and the two location fields. Property condition, floor, finishing, building age, amenities, and market changes are not represented in the current feature set.
- Location values must be supplied using the expected field names. Categories not seen in training are accepted by the encoder but may provide little useful signal.
- Review the dataset's source, usage rights, and target-price units before distributing predictions or interpreting them as a currency-denominated valuation.
- The evaluation script reports MSE and $R^2$; no specific score is stated here because results depend on the executed pipeline run.
