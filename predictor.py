
import pandas as pd
import joblib

from pathlib import Path


#Locate the saved machine learning model
BASE_DIR = Path(__file__).resolve().parent

MODEL_FILE = BASE_DIR / "models" / "occupancy_model.pkl"


#Load the trained model
model_data = joblib.load(MODEL_FILE)

pipeline = model_data["pipeline"]

facilities = model_data["facilities"]


#Generate an occupancy prediction
def predict_occupancy(facility, date, time):

    #Check that the facility exists in the training data
    if facility not in facilities:
        raise ValueError("Unknown facility: " + facility)

    #Combine date and time
    timestamp = pd.to_datetime(
        date + " " + time
    )

    #Extract the same features used during training
    hour = timestamp.hour

    minute = timestamp.minute

    day_of_week = timestamp.day_of_week

    is_weekend = int(day_of_week >= 5)


    #Create a DataFrame containing the prediction inputs
    input_data = pd.DataFrame([{
        "facility": facility,
        "hour": hour,
        "minute": minute,
        "day_of_week": day_of_week,
        "is_weekend": is_weekend
    }])


    #Generate the prediction
    prediction = pipeline.predict(input_data)[0]


    #Keep prediction between 0 and 100 percent
    prediction = max(0, min(100, prediction))

    prediction = round(float(prediction), 1)


    #Determine predicted occupancy level
    if prediction < 40:
        level = "Low traffic"

    elif prediction < 70:
        level = "Moderate"

    else:
        level = "Busy"


    #Return the prediction and model information
    return {
        "facility": facility,
        "date": date,
        "time": time,
        "predicted_occupancy": prediction,
        "level": level,
        "model": "Random Forest",
        "training_dates": int(model_data["training_dates"]),
        "model_mae": round(float(model_data["mae"]), 2),
        "baseline_mae": round(float(model_data["baseline_mae"]), 2),
        "experimental": True
    }


#Test the predictor independently
if __name__ == "__main__":

    facility = facilities[0]

    result = predict_occupancy(
        facility,
        "2026-12-03",
        "17:00"
    )

    print("\n--- CROWDCAST PREDICTION ---")

    for key, value in result.items():
        print(key, ":", value)
