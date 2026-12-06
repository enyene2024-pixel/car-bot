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

@app.route("/")
def home():
    return """
    <html><head><title>Car Bot Lagos</title>
    <style>body{font-family:Arial;max-width:600px;margin:20px auto;padding:10px} #box{border:1px solid #ccc;height:400px;overflow:auto;padding:10px} .me{color:blue} .bot{color:green}</style>
    </head><body>
    <h2>🚗 Car Bot - Lagos</h2>
    <p>Ask me about cars in stock!</p>
    <div id="box"></div><br>
    <input id="msg" style="width:80%;padding:10px" placeholder="e.g. Show me Toyota cars">
    <button onclick="send()" style="padding:10px">Send</button>
    <script>
    async function send(){
      let m=document.getElementById('msg').value;
      let box=document.getElementById('box');
      box.innerHTML+='<p class="me"><b>You:</b> '+m+'</p>';
      document.getElementById('msg').value='';
      let r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:m})});
      let d=await r.json();
      box.innerHTML+='<p class="bot"><b>Bot:</b> '+d.reply+'</p>';
      box.scrollTop=box.scrollHeight; 
          
    }
    </script></body></html>
    """

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_msg = data.get("message", "")
    cars = get_cars()
    cars_text = "\n".join([str(c) for c in cars])

    prompt = f"""You are Car Bot - Lagos, a friendly car salesman.

RULES:
- Never use tables. Never use | or --- or markdown tables.
- Always list each car on its own block like this:

🚗 Toyota Camry 2020
💰 Price: $15,000
🛣️ Mileage: 2,000 km
📍 Condition: Foreign Used

- Put a blank line between cars.
- If no cars match, say: Sorry, we don't have that in stock right now. What else can I show you?
- Keep it short and friendly.
  Cars in stock:
  {cars_text}
    User: {user_msg}"""

    res = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[{"role": "user", "content": prompt}]
    )
    return jsonify({"reply": res.choices[0].message.content})

if __name__ == "__main__":
    app.run(port=5000)
