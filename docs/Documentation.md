# Egyptian Real Estate Price Prediction

## Project Overview

This project predicts an estimated apartment sale price in Egypt from a small set of property and location attributes. It combines an Aqarmap data collection and preparation workflow, regression experiments, an AWS SageMaker training and evaluation pipeline, and a web application that sends prediction requests through API Gateway and AWS Lambda to a SageMaker real-time endpoint.

The estimate is intended as an initial reference for buyers and sellers. It is not a formal valuation, a guarantee of a sale price, or a listing recommendation system.

## 1. Problem Statement

Apartment prices vary considerably with neighborhood, compound or street, floor area, and the number of bedrooms and bathrooms. Buyers may not have a quick reference for whether a listing price is reasonable, while sellers may need an initial guide when setting a price.

The project frames this as a supervised regression problem: use historical apartment listings to estimate `Price` for a new apartment from its size, rooms, and location. The prediction is only as reliable as the data coverage and the relationship between the historical listings and the current market.

## 2. Proposed Solution

The application collects apartment listing data, prepares a tabular dataset, and trains a regression model. A user enters five property features in the web form. The Flask application forwards the request to API Gateway, Lambda invokes the SageMaker endpoint, and the predicted price is returned to the page.

The current model inputs are:

| Feature | Meaning |
| --- | --- |
| `Size` | Apartment area in square meters |
| `Bedrooms` | Number of bedrooms |
| `Bathrooms` | Number of bathrooms |
| `Main Location` | Main neighborhood or area |
| `Sub Location / Street` | Street, compound, or sub-location |

`Price` is the target value. The current model does not use property condition, finishing, floor, building age, amenities, payment plan, or live market data.

## 3. Technical Stack

| Area | Technologies and components |
| --- | --- |
| Data collection | Python, Playwright, Firefox, Beautiful Soup, pandas |
| Data analysis | Jupyter Notebook, pandas, NumPy, scikit-learn, XGBoost |
| Data preparation | pandas, scikit-learn `Pipeline` and `ColumnTransformer`, `RobustScaler`, `OneHotEncoder` |
| Model training | XGBoost `XGBRegressor` in an Amazon SageMaker training job |
| Model evaluation | scikit-learn MSE and $R^2$ metrics; SageMaker processing job |
| Model artifacts | joblib; Amazon S3; SageMaker Model Registry |
| Inference | SageMaker real-time endpoint and custom inference functions |
| API | AWS Lambda, API Gateway, boto3 |
| Web application | Python, Flask, HTML, CSS, JavaScript, Requests |

The modeling dependencies are pinned in [`src/requirements.txt`](../src/requirements.txt). The web app imports Flask and Requests; install these in the environment used to run the app.

## 4. Architecture

```mermaid
flowchart LR
	AQ[Aqarmap listings] --> SCR[Playwright scraper]
	SCR --> CLEAN[Cleaned CSV]
	CLEAN --> S3[Amazon S3]
	S3 --> PRE[SageMaker preprocessing job]
	PRE --> TRAIN[SageMaker training job]
	TRAIN --> EVAL[SageMaker evaluation job]
	EVAL --> REG[SageMaker Model Registry]
	REG -->|manual approval| EP[SageMaker real-time endpoint]
	USER[Customer or seller] --> WEB[Flask web app]
	WEB -->|JSON request| API[API Gateway]
	API --> LAMBDA[AWS Lambda]
	LAMBDA -->|invoke endpoint| EP
	EP --> LAMBDA
	LAMBDA --> API
	API --> WEB
	WEB --> USER
```

The training side is orchestrated by the SageMaker pipeline in [`aws/sagemaker/ml-pipeline.ipynb`](../aws/sagemaker/ml-pipeline.ipynb). The live prediction path is separate from local model training: the Flask app is a client of the deployed AWS API and does not load the model itself.

## 5. Data Gathering and Preparation

### Data Gathering

[`web-scraping/scraper.py`](../web-scraping/scraper.py) uses Playwright to open Aqarmap listing pages and Beautiful Soup to parse listing cards. It collects fields such as listing title, price, main and sub-location, size, bedrooms, bathrooms, listing URL, and source page. The current scraper URL targets apartments for sale in El Haram, and its script writes a sample CSV to the current working directory.

The modeling dataset is [`data/aqarmap_cleaned.csv`](../data/aqarmap_cleaned.csv). It has the following schema:

```text
Price, Main Location, Sub Location / Street, Size, Bedrooms, Bathrooms
```

The source scraper and the modeling CSV serve different roles: the scraper is a collection utility, while the cleaned CSV is the input consumed by the SageMaker preprocessing step. The scraper does not itself produce the exact final modeling dataset or perform all cleaning steps. Before collecting data, follow Aqarmap's terms, access restrictions, and applicable laws, and avoid sending excessive automated requests.

### Preparation

The exploratory notebook [`Real_Estate_Price_Prediction.ipynb`](../Real_Estate_Price_Prediction.ipynb) documents the analysis and model experiments. The SageMaker preprocessing entry point [`src/preprocess.py`](../src/preprocess.py) consumes the cleaned CSV and:

1. Selects `Price` as the target and the five columns listed above as features.
2. Splits records into training, validation, and test sets using a fixed `random_state=42`: approximately 70%, 15%, and 15%, respectively.
3. Fits transformations on the training data only to avoid leaking validation or test information into preprocessing.
4. Applies `log1p` followed by `RobustScaler` to `Size`, `Bedrooms`, and `Bathrooms`.
5. One-hot encodes `Main Location` and `Sub Location / Street`, ignoring categories not seen at fit time.
6. Writes label-first, headerless processed CSVs to SageMaker processing output folders and saves `preprocessor.joblib` for later inference.

The training pipeline reads the checked-in cleaned CSV. Re-running the scraper is not required for every model run.

## 6. Model Workflow

The exploratory notebook compares regression approaches, including linear regression, support vector regression, and XGBoost. It contains a recorded XGBoost test result of approximately $R^2 = 0.89$ and RMSE of 1,432,622.75 in the notebook output. Treat this as a result from that particular notebook run and split, not as a guaranteed production score; the SageMaker pipeline has its own evaluation output.

The repeatable AWS workflow is defined in `aws/sagemaker/ml-pipeline.ipynb` and uses the pipeline name `realestate-pipeline`:

1. **Preprocess:** a SageMaker scikit-learn processing job reads the raw CSV from S3, creates train/validation/test datasets, and stores the fitted preprocessor.
2. **Train:** a SageMaker training job fits `XGBRegressor` with 800 estimators and a fixed random seed. It reports validation MSE and $R^2$ and saves `model.joblib` alongside the fitted preprocessor.
3. **Evaluate:** a processing job loads the model artifact and scores the held-out test data. It writes MSE and $R^2$ to `evaluation.json`.
4. **Register:** the model artifact and metrics are registered in the `realestate-model` SageMaker Model Registry group with `PendingManualApproval` status.
5. **Approve and deploy:** an approved package is selected for deployment by `aws/sagemaker/endpoint.ipynb`.

Keeping the fitted preprocessing object with the model is important: prediction requests must receive the same transformations and feature ordering used at training time.

## 7. AWS Deployment

### Training and registration

The pipeline notebook uploads `data/aqarmap_cleaned.csv` to the SageMaker session's default S3 bucket under the `egypt-realestate` prefix. Its processing and training jobs use SageMaker scikit-learn framework version `1.2-1` and the notebook's configured `ml.m5.large` instance. The pipeline stores processed splits and evaluation output in S3, then registers the model and its metrics.

Before running the notebook, configure AWS credentials and a SageMaker execution role with permission to access the relevant S3 objects, create processing/training jobs, and register models. Confirm the AWS region and account in your own environment; saved notebook outputs may contain identifiers from an earlier run.

### Endpoint and API

[`aws/sagemaker/endpoint.ipynb`](../aws/sagemaker/endpoint.ipynb) finds an approved package in the registry, prepares an inference artifact containing `model.joblib`, `preprocessor.joblib`, and the custom inference code, then creates the endpoint `realestate-realtime` using an `ml.m5.large` production variant. The notebook includes a direct endpoint invocation for testing.

[`aws/lambda/realestate_invoke_lambda.py`](../aws/lambda/realestate_invoke_lambda.py) parses the API event body, invokes the SageMaker Runtime endpoint, and returns a JSON response. API Gateway exposes the Lambda function to the Flask application. The Lambda execution role needs permission to invoke the endpoint; API Gateway and Lambda must be configured to pass through the request and response as expected by the app.

AWS processing jobs, storage, and especially an always-on real-time endpoint can incur costs. Verify that endpoint resources are deleted or scaled down when the demo is not in use. The project configuration contains an API Gateway URL and a specific endpoint name; replace these with the values for your own deployment as needed.

## 8. User Guide

### Requirements

- Python installed in the local environment.
- Network access to the configured API Gateway URL.
- A deployed, healthy SageMaker endpoint behind the API and Lambda integration.
- Flask and Requests installed for the local web application.

Install the web app dependencies and launch the Flask server from the repository root:

```bash
python -m pip install Flask requests
python app.py
```

Open `http://127.0.0.1:8080` in a browser. This is a Flask WSGI application; run it with `python app.py` or a WSGI server rather than Uvicorn directly, which expects an ASGI application.

### Making a prediction

1. Choose one of the available districts.
2. Choose a compound or street from the list for that district.
3. Enter size in square meters and the bedroom and bathroom counts.
4. Select **Estimate property price** and wait for the API response.
5. Read the estimated amount shown in EGP. If a request fails, the page displays the returned error.

The page's district options are a curated subset, and street/compound options are loaded from distinct values in the cleaned dataset. Predictions for locations with limited or no training examples may be less reliable.

### Request and response shape

The web page submits the five model features as JSON to the Flask `/predict` route. Flask wraps the request in the format expected by the current API Gateway/Lambda integration. The SageMaker inference handler responds with a list containing a `price`, for example:

```json
[{"price": 1558884.0}]
```

The Flask route accepts either that list form or a direct object with a `price` property.

## 9. App Demo

The screenshot below is the intended demo image location. The image attachment from the conversation is not currently present as a file in the repository; save the supplied screenshot as `docs/assets/app-demo.png` for this image reference to render.

![Property Price Estimator app demo](assets/app-demo.png)

The demo shows the dark teal and navy estimator interface with district and compound/street selectors, apartment detail fields, an estimate action, and a sample result displayed in EGP.

## 10. Project Timeline

| Period | Phase | Planned work |
| --- | --- | --- |
| W1–W3 | Data collection | Scraping, cleaning and feature preparation |
| W4–W7 | Modelling | Models compared, tuned and validated |
| W8–W10 | Application build | API, front end and deployment |
| W11–W12 | Documentation | Report, manual and final demo |

## Repository Map

| Path | Description |
| --- | --- |
| `app.py` | Flask web interface and API Gateway client |
| `web-scraping/scraper.py` | Aqarmap listing scraper |
| `data/aqarmap_cleaned.csv` | Cleaned dataset consumed by preprocessing |
| `src/preprocess.py` | SageMaker data split and preprocessing job |
| `src/train.py` | XGBoost training entry point |
| `src/evaluate.py` | Test-set evaluation and metrics report |
| `src/requirements.txt` | Pinned modeling dependencies |
| `aws/sagemaker/ml-pipeline.ipynb` | SageMaker pipeline definition and execution |
| `aws/sagemaker/endpoint.ipynb` | Model package selection, endpoint setup, and testing |
| `aws/sagemaker/inference.py` | Model loading, request parsing, preprocessing, and prediction |
| `aws/lambda/realestate_invoke_lambda.py` | Lambda handler that invokes SageMaker Runtime |
| `Real_Estate_Price_Prediction.ipynb` | Exploratory analysis and model experiments |
| `docs/Documentation.md` | Project documentation |

## Limitations and Future Improvements

- A historical listing price is not necessarily a final sale price, and market conditions may change after the training data was collected.
- The model uses only five features and does not account for many factors affecting property value, such as condition, floor, finishing, amenities, age, or payment terms.
- One-hot encoding accepts unseen location strings but cannot learn meaningful effects for categories absent from training.
- The curated app districts and CSV categories should be kept aligned; name spelling and inconsistent location normalization can reduce prediction quality.
- Expand data collection to additional real-estate websites using a responsible crawler, normalize and merge the sources into a larger dataset, then retrain and evaluate an improved model on the broader coverage.
- Add a data provenance and licensing review, automated data-quality checks, and periodic retraining before using this as a customer-facing valuation service.
- Track production metrics and model drift, and compare predictions with trustworthy sale-price data when available.
- Consider moving the API URL, endpoint name, and other deployment-specific values into environment/configuration settings instead of hard-coding them.
