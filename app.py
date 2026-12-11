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
BOOKING = {"stage": "idle", "day": ""}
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
    let history = [];
async function send(){
    let m=document.getElementById('msg').value;
    if(!m) return;
    let box=document.getElementById('box');
    box.innerHTML+='<p class="me"><b>You:</b> '+m+'</p>';
    document.getElementById('msg').value='';
    history.push({role:'user', content:m});
    let r=await fetch('/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:m,history:history})});
    let d=await r.json();
    history.push({role:'assistant', content:d.reply});
    box.innerHTML+='<p class="bot"><b>Bot:</b> '+d.reply+'</p>';
    box.scrollTop=box.scrollHeight;
}
    </script></body></html>
    """



@app.route("/chat", methods=["POST"])
def chat():
    global LAST_CAR
    global BOOKING
    data = request.get_json()
    user_msg = data.get("message", "").strip()
    lower = user_msg.lower()
    cars = get_cars()
    cars_text = "\n".join([str(c) for c in cars])
    history = data.get("history", [])
    history_text = "\n".join([f"{m['role']}: {m['content']}" for m in history[-8:]])

    # --- 1. Update LAST_CAR if user named a car ---
    # --- FIX: Silly questions - don't trigger booking ---
    if any(w in lower for w in ["fire resistant", "fly", "flying", "swim", "swimming", "under water", "bulletproof"]):
        return jsonify({"reply": "Haha no, our cars can't fly or swim, but they can take you anywhere in Enugu comfortably! Do you want to book one for today or tomorrow?"})
    
    # --- FIX: If booking already done, don't start new one on "yes" ---
    if BOOKING["stage"] == "done" and lower in ["yes", "yeah", "ok", "okay"]:
        return jsonify({"reply": "Your booking is already saved! Do you want to book another car, or ask something else?"})   
    # --- Find LAST CAR from full conversation, not global ---
    full_text = history_text + "\nUser: " + user_msg
    full_lower = full_text.lower()
    last_pos = -1
    found_car = LAST_CAR["name"]  # fallback
    for car in ["toyota camry", "toyota corolla", "lexus rx 350", "honda accord"]:
        pos = full_lower.rfind(car)
        if pos > last_pos:
            last_pos = pos
            if car == "toyota camry":
                found_car = "Toyota Camry"
            if car == "toyota corolla":
                found_car = "Toyota Corolla"
            if car == "lexus rx 350":
                found_car = "Lexus RX 350"
            if car == "honda accord":
                found_car = "Honda Accord"
    LAST_CAR["name"] = found_car

    # --- 2. BOOKING: User answered the day ---
    if BOOKING["stage"] == "waiting_day" and lower in ["today", "tomorrow"]:
        BOOKING["day"] = lower
        BOOKING["stage"] = "waiting_contact"
        return jsonify({"reply": f"Perfect! {lower.capitalize()} for the {LAST_CAR['name']}. What is your name and phone for confirmation?"})

    # --- 3. BOOKING: User gave name + phone ---
    if BOOKING["stage"] == "waiting_contact":
        # If message has numbers (phone) - treat as contact
        has_number = any(ch.isdigit() for ch in user_msg)
        if has_number:
            day = BOOKING["day"]
            car = LAST_CAR["name"]
            BOOKING["stage"] = "idle"
            BOOKING["day"] = ""
                # --- Save to Google Sheet via Google Form (works) ---
    try:
        import requests as req_form
        form_url = "https://docs.google.com/forms/d/e/1FAIpQLSdUEaz1LMyxqsALKTTPwa24ETs8yVFyhSW-9IPx3C0jjorE1g/formResponse"
        form_data = {
    "entry.360609676": name,
    "entry.2042602231": phone,
    "entry.1075566173": LAST_CAR.get("name", ""),
    "entry.1792460431": BOOKING.get("day", ""),
    "entry.1864518171": "Booked via Bot",
    "submit": "Submit"
}
requests.post("https://docs.google.com/forms/d/e/1FAIpQLSchsCmHR9pfW-agly7RyQ_DPVACXvQjfC6QO6rtIOeZZzoirw/formResponse", data=form_data, timeout=10)
    except:
        pass
    final_car = LAST_CAR.get("name", "car")
    final_day = BOOKING.get("day", "today")
    # --- Save to Sheet uses final_car, final_day ---
    # --- Reset ---
    BOOKING["stage"] = "idle"
    BOOKING["day"] = ""
    LAST_CAR["name"] = None
    return jsonify({"reply": f"Done! Viewing for {final_car} on {final_day.capitalize()} booked. We will call you to confirm. Thank you!"})
    # --- 4. User said YES ---
    if lower in ["yes", "yeah", "yep", "yes please", "yes i want", "ok yes"] and LAST_CAR["name"] != "None yet":
        if BOOKING["stage"] == "idle":
            BOOKING["stage"] = "waiting_day"
            return jsonify({"reply": f"Great! For the {LAST_CAR['name']}, what day works for you - Today or Tomorrow?"})
        # If we are already waiting for day/contact, don't loop - just repeat the question
        if BOOKING["stage"] == "waiting_day":
            return jsonify({"reply": f"For the {LAST_CAR['name']}, what day works for you - Today or Tomorrow?"})
        if BOOKING["stage"] == "waiting_contact":
            return jsonify({"reply": "Please send your name and phone for confirmation."})

    # --- 5. User said THAT ONE / IT ---
    if lower in ["that one", "that car", "it", "the first one", "the second one"] and LAST_CAR["name"] != "None yet":
        return jsonify({"reply": f"Okay, the {LAST_CAR['name']} - do you want to book a viewing for it?"})

    # --- 6. User said BOOK / VIEWING / TEST DRIVE ---
    if "book" in lower or "viewing" in lower or "test drive" in lower or "test-drive" in lower:
        if LAST_CAR["name"] != "None yet":
            BOOKING["stage"] = "waiting_day"
            return jsonify({"reply": f"Perfect! For the {LAST_CAR['name']}, what day works for you - Today or Tomorrow?"})

    # --- 7. Normal AI reply ---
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
