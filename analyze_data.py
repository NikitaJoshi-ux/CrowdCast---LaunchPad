
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path


#Locate the historical data
BASE_DIR = Path(__file__).resolve().parent

DATA_FILE = BASE_DIR / "data" / "crowdcast_data.csv"


#Load the data
df = pd.read_csv(DATA_FILE)

original_count = len(df)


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

df["capacity"] = pd.to_numeric(
    df["capacity"],
    errors="coerce"
)

df = df.dropna(
    subset=["timestamp", "facility", "percent", "capacity"]
)

df = df[df["capacity"] > 0]

df = df[df["percent"].between(0, 100)]

df = df.drop_duplicates(
    subset=["timestamp", "facility"]
)

df = df.sort_values("timestamp")

if df.empty:
    raise ValueError("No usable observations found.")


#Extract time features
df["date"] = df["timestamp"].dt.date

df["hour"] = df["timestamp"].dt.hour

df["day"] = df["timestamp"].dt.day_name()

df["day_of_week"] = df["timestamp"].dt.day_of_week


#General dataset information
print("\n--- DATASET OVERVIEW ---")

print("Original observations:", original_count)

print("Usable observations:", len(df))

print("Excluded observations:", original_count - len(df))

print("Facilities:", df["facility"].nunique())

print("Collection dates:", df["date"].nunique())

print("First observation:", df["timestamp"].min())

print("Latest observation:", df["timestamp"].max())

print("Unique collection timestamps:",
      df["timestamp"].nunique())


#Observations per collection date
print("\n--- OBSERVATIONS PER DATE ---")

print(df.groupby("date").size())


#Observations per day of the week
days = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday"
]

day_counts = df.groupby("day").size().reindex(
    days,
    fill_value=0
)

print("\n--- OBSERVATIONS PER WEEKDAY ---")

print(day_counts)


#Observations per hour
hour_counts = df.groupby("hour").size().reindex(
    range(24),
    fill_value=0
)

print("\n--- OBSERVATIONS PER HOUR ---")

print(hour_counts)


#Identify missing coverage
missing_days = day_counts[day_counts == 0].index.tolist()

missing_hours = hour_counts[hour_counts == 0].index.tolist()

print("\n--- MISSING DATA COVERAGE ---")

print("Missing weekdays:", missing_days)

print("Missing hours:", missing_hours)


#Facility statistics
facility_stats = df.groupby("facility")["percent"].agg(
    ["count", "mean", "min", "max", "std"]
)

print("\n--- FACILITY STATISTICS ---")

print(facility_stats.round(2))


#Create data coverage visualizations
fig, axes = plt.subplots(
    2, 2,
    figsize=(15, 10)
)


#Plot 1: Observations per date
df.groupby("date").size().plot(
    kind="bar",
    ax=axes[0, 0],
    color="#CFB991"
)

axes[0, 0].set_title("Observations per Date")

axes[0, 0].set_ylabel("Observations")

axes[0, 0].tick_params(axis="x", rotation=45)


#Plot 2: Observations per weekday
day_counts.plot(
    kind="bar",
    ax=axes[0, 1],
    color="#CFB991"
)

axes[0, 1].set_title("Observations per Weekday")

axes[0, 1].set_ylabel("Observations")

axes[0, 1].tick_params(axis="x", rotation=45)


#Plot 3: Observations per hour
hour_counts.plot(
    kind="bar",
    ax=axes[1, 0],
    color="#CFB991"
)

axes[1, 0].set_title("Observations per Hour")

axes[1, 0].set_xlabel("Hour of Day")

axes[1, 0].set_ylabel("Observations")


#Plot 4: Average occupancy per hour
hourly_occupancy = df.groupby("hour")["percent"].mean()

hourly_occupancy = hourly_occupancy.reindex(range(24))

hourly_occupancy.plot(
    kind="line",
    marker="o",
    ax=axes[1, 1],
    color="#80632D"
)

axes[1, 1].set_title("Average Recorded Occupancy per Hour")

axes[1, 1].set_xlabel("Hour of Day")

axes[1, 1].set_ylabel("Occupancy (%)")

axes[1, 1].set_ylim(0, 100)

axes[1, 1].set_xticks(range(0, 24, 2))

axes[1, 1].grid(alpha=0.3)


#Display and save the visualizations
fig.suptitle(
    "CrowdCast Historical Data Analysis",
    fontsize=18,
    fontweight="bold"
)

plt.tight_layout()

OUTPUT_FILE = BASE_DIR / "data" / "data_analysis.png"

plt.savefig(
    OUTPUT_FILE,
    dpi=150,
    bbox_inches="tight"
)

print("\nAnalysis saved to:", OUTPUT_FILE)

plt.show()
