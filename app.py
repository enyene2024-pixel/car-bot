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
    history = data.get("history", [])
    # Keep last 8 messages, don't cut off the last one
    history_text = "\n".join([f"{m['role']}: {m['content']}" for m in history[-8:]])

    # --- FORCE MEMORY: Find last car mentioned ---
    last_car = "None yet"
    full_text = history_text + "\nUser: " + user_msg
    for c in cars:
        # c looks like {'name': 'Toyota Corolla', ...} or a string - check both
        car_name = str(c)
        # Try to match common names
        for name in ["Toyota Camry", "Toyota Corolla", "Lexus RX 350", "Honda Accord"]:
            if name.lower() in full_text.lower():
                last_car = name

    prompt = f"""
You are Car Bot - Lagos. Car sales assistant for Enugu Auto Deals.

CRITICAL MEMORY:
LAST CAR DISCUSSED = {last_car}
If LAST CAR is not "None yet", the user is talking about THAT car unless they clearly name a different car.

RULES:
1. NEVER list all cars at once. Max 2 cars.
2. Keep replies short (max 3 lines). Simple English. Friendly Nigerian tone.
3. Ask ONE question at a time.
4. If user says "Yes", "Yes that one", "that one", "it", "that car" - they mean LAST CAR DISCUSSED. Do NOT ask "What kind of car are you looking for?" EVER after a car has been discussed.
5. If user says "Yes" after you asked "Is this the car you're looking for?" - it means YES to LAST CAR. Next step: Ask "Do you want to book a viewing for the {last_car}?"
6. BOOKING FLOW:
- User says "Book a viewing" / "Test drive" / "I want to see it" -> Use LAST CAR. Do NOT ask which car.
- Ask ONLY: "What day works for you - Today or Tomorrow?"
- After day, ask ONLY: "What is your name and phone for confirmation?"
- After phone, confirm: "Done! Viewing for {last_car} on [DAY] booked. We will call you."
7. If you don't know something, say: "Let me confirm with the dealer" - don't invent price.

Cars available:
{cars_text}

Conversation so far:
{history_text}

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
