
from flask import Flask, render_template, jsonify
import pandas as pd
from pathlib import Path

from predictor import predict_occupancy
from flask import request

app = Flask(__name__)

DATA_FILE = Path(__file__).resolve().parent / "data" / "crowdcast_data.csv"


#Display the CrowdCast website
@app.route("/")
def home():
    return render_template("index.html")


#Retrieve the latest occupancy data
@app.route("/api/facilities")
def facilities():

    df = pd.read_csv(DATA_FILE)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], format="mixed"
    )

    #Select the most recent collection
    latest = df[df["timestamp"] == df["timestamp"].max()]

    results = []

    for _, row in latest.iterrows():

        results.append({
            "name": str(row["facility"]),
            "current": int(row["current"]),
            "capacity": int(row["capacity"])
        })

    return jsonify(results)



#Retrieve historical hourly occupancy
@app.route("/api/history/<path:facility>")
def history(facility):

    df = pd.read_csv(DATA_FILE)

    df["timestamp"] = pd.to_datetime(
        df["timestamp"], format="mixed"
    )

    #Select the requested facility
    df = df[df["facility"] == facility].copy()

    #Remove invalid occupancy values
    df["percent"] = pd.to_numeric(
        df["percent"], errors="coerce"
    )

    df = df[df["percent"].between(0, 100)]

    #Extract the hour from each timestamp
    df["hour"] = df["timestamp"].dt.hour

    #Calculate average occupancy for each hour
    hourly = df.groupby("hour")["percent"].mean()

    results = []

    for hour in range(24):

        results.append({
            "hour": hour,
            "average": round(float(hourly[hour]), 1)
            if hour in hourly.index else None
        })

    return jsonify(results)




#Generate a machine learning occupancy forecast
@app.route("/api/predict")
def predict():

    #Retrieve inputs from the website
    facility = request.args.get("facility")
    date = request.args.get("date")
    time = request.args.get("time")

    #Check that all inputs were provided
    if not facility or not date or not time:

        return jsonify({
            "error": "Facility, date, and time are required."
        }), 400

    try:

        #Generate prediction using the trained model
        result = predict_occupancy(
            facility,
            date,
            time
        )

        return jsonify(result)

    except ValueError as error:

        return jsonify({
            "error": str(error)
        }), 400

    except Exception:

        app.logger.exception("Prediction failed")

        return jsonify({
            "error": "Unable to generate prediction."
        }), 500


#Run the Flask server
if __name__ == "__main__":
    app.run(debug=True)

