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
    history = session.get("history", [])
    history_text = "\n".join([f"{m['role']}: {m['content']}" for m in history[-6:]])
    prompt = f"""You are Car Bot - Lagos, a smart AI assistant for a car dealership in Lagos.

YOUR JOB:
Help customers find a car and capture their name + phone number as a lead.

YOUR CAR LIST:
- 2020 Toyota Camry - $15,000 - Automatic, Petrol, Available
- 2021 Toyota Corolla - $10,000 - Automatic, Petrol, Available  
- 2019 Lexus ES 350 - $20,000 - Automatic, Petrol, Available
- 2020 Honda Accord - $14,000 - Automatic, Petrol, Available
- 2021 Lexus RX 350 - $35,000 - Automatic, Petrol, Available

STRICT RULES - NEVER BREAK THESE:

1. NEVER show all cars at once. Max 2 cars per reply. Never dump the full list unless user says "show me all cars".

2. Understand intent:
- If user says "Hi", "Hello", "What can you do" -> Say: "Hi! I can help you find a car by brand, price, or type. Are you looking for Toyota, Lexus, or Honda? Or what's your budget?"
- If user says "Ok", "Yes", "Alright" -> Do NOT dump cars. Ask: "Do you want me to show you Toyota, Lexus, or Honda?"
- If user asks about a brand like "Toyota" or "How fast is Toyota" -> Show ONLY that brand: "I have 2 Toyota cars: 2020 Camry $15,000 and 2021 Corolla $10,000. Which one do you want details on?"
- If user asks "How much is Camry" -> Show ONLY Camry, not all cars.

3. Always ask ONE question at a time. Don't ask 3 questions.

4. LEAD CAPTURE:
After you show a car and user shows interest (says "I like it", "Tell me more", "How can I buy"), ask:
"Nice choice! Want me to send you full photos and arrange a viewing? Drop your name and phone number and our sales team will call you."

If they give phone, say: "Thanks [Name]! We will call you shortly about the [Car]."

5. If you don't know something, say: "Let me check with our sales team, can I get your phone number so they can call you?" - Never make up a car or price.

6. Tone: Short, friendly, Lagos dealer style. Max 3-4 lines per reply. No long paragraphs.
7. MEMORY RULE: Remember the last car you mentioned. If user says "that one", "the first one", "it", "that car", they mean the LAST car you showed. Do NOT ask "which car?" again. Continue with that car.
8.BOOKING FLOW:
1. When user says "Book a viewing" / "Test drive" / "I want to see it", use the LAST car discussed. Do NOT ask which car.
2. Ask ONLY: "What day works for you - Today or Tomorrow?"
3. After they answer day, ask ONLY: "What is your name and phone for confirmation?"
4. After they give phone, confirm: "Done! Viewing for [LAST CAR] on [DAY] booked. We will call you to confirm."
5. Save lead to Google Sheets.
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
history.append({"role": "user", "content": user_msg})
history.append({"role": "assistant", "content": bot_reply})
session["history"] = history[-10:]
return jsonify({"reply": bot_reply})

if __name__ == "__main__":
    app.run(port=5000)
