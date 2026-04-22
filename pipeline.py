import pandas as pd
import requests
import mysql.connector
import logging
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2
#___________DB SETUP_________________#
logging.basicConfig(filename="pipeline.log", level=logging.INFO)

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Tanishq07@"
)

cursor = conn.cursor()
cursor.execute("CREATE DATABASE IF NOT EXISTS earthquake")
cursor.execute("USE earthquake")

cursor.execute("""
CREATE TABLE IF NOT EXISTS alert_log (
    id VARCHAR(50) PRIMARY KEY,
    timestamp DATETIME,
    latitude FLOAT,
    longitude FLOAT,
    magnitude FLOAT,
    depth FLOAT,
    distance_km FLOAT,
    severity VARCHAR(20),
    depth_category VARCHAR(20)
)
""")

#___________EXTRACTION___________#
def extraction():
    try:
        url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
        response = requests.get(url)
        data = response.json()
        logging.info("URL EXTRACTED SUCCESSFULLY")
        return data["features"]
    except Exception as e:
        print(e)
        return None
    
#________________DISTANCE______________#
def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    c = 2 * atan2(sqrt(a), sqrt(1-a))

    return R * c
#_________________SEVERITY________________#
def classify_severity(mag):
    if mag >= 7:
        return "Severe"
    elif mag >= 5:
        return "Moderate"
    else:
        return "Mild"

def classify_depth(depth):
    if depth < 70:
        return "Shallow"
    elif depth < 300:
        return "Intermediate"
    else:
        return "Deep"
    
#___________LOAD______________#
def load(processed):
    for row in processed:
        try:
            cursor.execute("""
                INSERT INTO alert_log 
                (id, timestamp, latitude, longitude, magnitude, depth, distance_km, severity, depth_category)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE id=id
            """, row)
        except Exception as e:
            logging.error(f"Insert failed: {e}")

    conn.commit()
#______________TRANSFORM__________#
def transform(df, lat, lon):
    processed = []

    for eq in df:
        props = eq['properties']
        coords = eq['geometry']['coordinates']

        if not coords or len(coords) < 3:
            continue

        if props['mag'] is None or coords[2] is None:
            continue

        mag = props['mag']
        if mag <= 4.0:
            continue

        alat, alon, depth = coords[1], coords[0], coords[2]

        timestamp = pd.to_datetime(props['time'], unit='ms').to_pydatetime()

        distance = calculate_distance(lat, lon, alat, alon)

        severity = classify_severity(mag)
        depth_cat = classify_depth(depth)

        processed.append((
            eq['id'], timestamp, alat, alon, mag, depth,
            distance, severity, depth_cat
        ))

    return processed
           
    


#___________RUN_PIPELINE___________#
def run_pipeline(lat, lon):
    df = extraction()

    if df is None:
        print("API failed")
        return

    processed = transform(df, lat, lon)
    load(processed)

    logging.info("pipeline executed successfully")

#____________START_____________#
if __name__ == "__main__":
    # USER_LAT = 28.6139   DELHI
    # USER_LON = 77.2090
    user_lat = float(input("Enter the Latitude :  "))
    user_lon = float(input("Enter the Longitude: "))
    run_pipeline(user_lat,user_lon)