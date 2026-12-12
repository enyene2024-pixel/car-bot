from flask import Flask, request, jsonify
from flask_cors import CORS
import csv, io, urllib.request
from groq import Groq
import os

app = Flask(__name__)
CORS(app)

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# YOUR SHEET ID IS HERE - DO NOT DELETE THIS LINE
SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vR36wSISnskANMuE-bu861ahKfs6cNw23NzkZI5aM-BhrfugwAM0ez6yFA85uFQ_AMAeE1CjrGUoHh9/pub?output=csv"

def get_cars():
    # 1. Try Google Sheets LIVE first
    try:
        with urllib.request.urlopen(SHEET_CSV_URL, timeout=10) as r:
            text = r.read().decode('utf-8')
        reader = csv.DictReader(io.StringIO(text))
        cars = list(reader)
        if cars:
            print("Loaded from Google Sheets:", len(cars))
            return cars
    except Exception as e:
        print("Sheets failed, using fallback:", e)

    # 2. Fallback - use local cars.csv
    try:
        with open("cars.csv", newline='', encoding='utf-8') as f:
            cars = list(csv.DictReader(f))
            print("Loaded from local cars.csv:", len(cars))
            return cars
    except Exception as e:
        print("Local file also failed:", e)
        return []

@app.route("/", methods=["GET"])
def home():
    return "Car Bot is running!"

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_msg = data.get("message", "")
    cars = get_cars()
    cars_text = "\n".join([str(c) for c in cars])

    prompt = f"""You are a car sales assistant in Lagos, Nigeria.
    Use ONLY this car list from Google Sheets:
    {cars_text}
    If a car is not in the list, say you don't have it.
    User: {user_msg}"""

    res = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}]
    )
    return jsonify({"reply": res.choices[0].message.content})

if __name__ == "__main__":
    app.run(port=5000)