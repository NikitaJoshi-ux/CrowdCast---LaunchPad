
import pandas as pd
import numpy as np
import joblib

from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error
from sklearn.metrics import mean_squared_error
from sklearn.metrics import r2_score


#File locations
BASE_DIR = Path(__file__).resolve().parent

DATA_FILE = BASE_DIR / "data" / "crowdcast_data.csv"
MODEL_FILE = BASE_DIR / "models" / "occupancy_model.pkl"


#Load historical occupancy data
df = pd.read_csv(DATA_FILE)

print("Original observations:", len(df))


#Clean the data
df["timestamp"] = pd.to_datetime(
    df["timestamp"],
    format="mixed",
    errors="coerce"
)

df["percent"] = pd.to_numeric(
    df["percent"],
    errors="coerce"
)

df = df.dropna(
    subset=["timestamp", "facility", "percent"]
)

df = df[df["capacity"] > 0]

df = df[df["percent"].between(0, 100)]

df = df.drop_duplicates(
    subset=["timestamp", "facility"]
)

df = df.sort_values("timestamp").reset_index(drop=True)

print("Usable observations:", len(df))
print("Facilities:", df["facility"].nunique())


#Feature engineering
df["hour"] = df["timestamp"].dt.hour

df["minute"] = df["timestamp"].dt.minute

df["day_of_week"] = df["timestamp"].dt.day_of_week

df["is_weekend"] = (
    df["day_of_week"] >= 5
).astype(int)


#Define the model inputs
features = [
    "facility",
    "hour",
    "minute",
    "day_of_week",
    "is_weekend"
]


#Separate training and testing data chronologically
df["collection_date"] = df["timestamp"].dt.date

dates = sorted(df["collection_date"].unique())

if len(dates) < 2:
    raise ValueError(
        "At least two collection dates are required."
    )

split_index = max(1, int(len(dates) * 0.8))

split_date = dates[split_index]

train = df[df["collection_date"] < split_date]

test = df[df["collection_date"] >= split_date]


#Separate features and target variable
X_train = train[features]
y_train = train["percent"]

X_test = test[features]
y_test = test["percent"]

print("\nTraining observations:", len(train))
print("Testing observations:", len(test))
print("Collection dates:", len(dates))
print("Testing begins:", split_date)


#Convert facility names into numerical features
preprocessor = ColumnTransformer(
    transformers=[
        (
            "facility_encoder",
            OneHotEncoder(handle_unknown="ignore"),
            ["facility"]
        ),
        (
            "numerical_features",
            "passthrough",
            [
                "hour",
                "minute",
                "day_of_week",
                "is_weekend"
            ]
        )
    ]
)


#Create the Random Forest model
model = RandomForestRegressor(
    n_estimators=200,
    max_depth=12,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1
)


#Combine preprocessing and machine learning
pipeline = Pipeline([
    ("preprocessor", preprocessor),
    ("model", model)
])


#Train the model
print("\nTraining CrowdCast model...")

pipeline.fit(X_train, y_train)


#Generate predictions on testing data
predictions = pipeline.predict(X_test)


#Evaluate model performance
mae = mean_absolute_error(y_test, predictions)

rmse = np.sqrt(
    mean_squared_error(y_test, predictions)
)

r2 = r2_score(y_test, predictions)

print("\n--- MODEL PERFORMANCE ---")

print("Mean Absolute Error:", round(mae, 2))
print("Root Mean Squared Error:", round(rmse, 2))
print("R-squared:", round(r2, 3))


#Compare against a simple historical average
facility_averages = train.groupby(
    "facility"
)["percent"].mean()

baseline_predictions = test["facility"].map(
    facility_averages
).fillna(y_train.mean())

baseline_mae = mean_absolute_error(
    y_test,
    baseline_predictions
)

print("\n--- BASELINE COMPARISON ---")

print("Baseline MAE:", round(baseline_mae, 2))
print("Random Forest MAE:", round(mae, 2))

if mae < baseline_mae:
    print("Random Forest outperformed the baseline.")
else:
    print("Historical average performed better.")


#Retrain the final model using all available data
pipeline.fit(df[features], df["percent"])


#Create the models folder if needed
MODEL_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)


#Save the trained model and facility names
joblib.dump(
    {
        "pipeline": pipeline,
        "facilities": sorted(df["facility"].unique()),
        "training_dates": len(dates),
        "mae": mae,
        "baseline_mae": baseline_mae
    },
    MODEL_FILE
)

print("\nModel successfully saved!")
print("Location:", MODEL_FILE)


#Warn about limited training data
if len(dates) < 14:
    print(
        "\nWARNING: Limited historical data. "
        "Predictions should be considered experimental."
    )
