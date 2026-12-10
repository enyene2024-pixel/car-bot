from flask import Flask, request, jsonify,session
from flask_cors import CORS
import csv, io, urllib.request
from groq import Groq
import os

app = Flask(__name__)
CORS(app)
app.secret_key = os.environ.get("SECRET_KEY", "car-bot-secret-123")
client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# YOUR SHEET ID IS HERE - DO NOT DELETE THIS LINE
SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/e/2PACX-1vR36wSISnskANMuE-bu861ahKfs6cNw23NzkZI5aM-BhrfugwAM0ez6yFA85uFQ_AMAeE1CjrGUoHh9/pub?output=csv"
LAST_CAR = {"name": "None yet"}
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
    global LAST_CAR
    data = request.get_json()
    user_msg = data.get("message", "").strip()
    lower = user_msg.lower()
    cars = get_cars()
    cars_text = "\n".join([str(c) for c in cars])
    history = data.get("history", [])
    history_text = "\n".join([f"{m['role']}: {m['content']}" for m in history[-8:]])

    # --- Update LAST_CAR if user named a car ---
    for name in ["Toyota Camry", "Toyota Corolla", "Lexus RX 350", "Honda Accord", "Camry", "Corolla", "Lexus", "Accord"]:
        if name.lower() in lower:
            if name in ["Camry"]:
                name = "Toyota Camry"
            if name in ["Corolla"]:
                name = "Toyota Corolla"
            if name in ["Lexus"]:
                name = "Lexus RX 350"
            if name in ["Accord"]:
                name = "Honda Accord"
            LAST_CAR["name"] = name

    # --- DETERMINISTIC YES HANDLING - Don't let AI decide ---
    if lower in ["yes", "yeah", "yep", "yes please", "yes i want", "ok yes"] and LAST_CAR["name"] != "None yet":
        return jsonify({"reply": f"Great! Do you want to book a viewing for the {LAST_CAR['name']}?"})

    if lower in ["that one", "that car", "it", "the first one", "the second one"] and LAST_CAR["name"] != "None yet":
        return jsonify({"reply": f"Okay, the {LAST_CAR['name']} - do you want to book a viewing for it?"})

    if "book" in lower or "viewing" in lower or "test drive" in lower:
        if LAST_CAR["name"] != "None yet":
            return jsonify({"reply": f"Perfect! For the {LAST_CAR['name']}, what day works for you - Today or Tomorrow?"})

    prompt = f"""
You are Car Bot - Lagos. Car sales assistant for Enugu Auto Deals.
LAST CAR DISCUSSED = {LAST_CAR['name']}
If user says Yes / that one / it, they mean LAST CAR. NEVER ask "What kind of car are you looking for?" if LAST CAR is not "None yet".
Keep replies short (max 3 lines). Ask ONE question at a time.
Cars: {cars_text}
History: {history_text}
User: {user_msg}
Assistant:
"""
    res = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {"role": "system", "content": prompt},
            *history,
            {"role": "user", "content": user_msg}
        ]
    )
    bot_reply = res.choices[0].message.content
    return jsonify({"reply": bot_reply})
if __name__ == "__main__":
    app.run(port=5000)
