# app.py (The Final SIH Presentation Version)

import sqlite3
from flask import Flask, render_template, request
import os
import google.generativeai as genai
from apscheduler.schedulers.background import BackgroundScheduler
import datetime

app = Flask(__name__)

# --- CONFIGURATION ---
# Your API key has been inserted here.
GOOGLE_API_KEY = "AIzaSyCIRszDPqKAAT1bNO6RZhNcMDcynnS2BIw" 
genai.configure(api_key=GOOGLE_API_KEY)
# --- END CONFIGURATION ---

# =================================================================
# DATABASE SETUP
# =================================================================
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS faqs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intent TEXT NOT NULL UNIQUE,
            question TEXT NOT NULL,
            answer TEXT NOT NULL
        )
    """)           
    cursor.execute("SELECT COUNT(*) FROM faqs")
    count = cursor.fetchone()[0]
    if count == 0:
        sample_faqs = [
            ("dengue_symptoms", "What are the symptoms of dengue?",
             "Common symptoms include high fever, headache, pain behind the eyes, and joint and muscle pain."),
            ("malaria_prevention", "How can I prevent malaria?",
             "Prevent malaria by using mosquito nets, applying insect repellent, and removing stagnant water around your home."),
            ("newborn_vaccination", "What is the vaccination schedule for a newborn?",
             "A newborn should get the BCG, Oral Polio Vaccine (OPV 0), and Hepatitis B (Birth Dose) vaccines."),
            ("covid_symptoms", "What are the symptoms of covid?",
             "Common symptoms are fever, cough, tiredness, and loss of taste or smell. Seek medical help for severe symptoms."),
            ("common_cold_treatment", "How to treat a common cold?",
             "For a common cold, general advice includes rest, staying hydrated, and using over-the-counter remedies for symptoms. This is not a substitute for medical advice.")
        ]
        cursor.executemany(
            "INSERT INTO faqs (intent, question, answer) VALUES (?, ?, ?)", 
            sample_faqs
        )
    conn.commit()
    conn.close()

with app.app_context():
    init_db()

# =================================================================
# LOAD MODELS & INITIALIZE SCHEDULER
# =================================================================
print("Initializing models...")
generation_config = { "temperature": 0.7, "top_p": 1, "top_k": 1, "max_output_tokens": 2048 }
safety_settings = [
    {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
    {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_MEDIUM_AND_ABOVE"},
]
generative_model = genai.GenerativeModel(
    model_name="models/gemini-1.5-flash-latest",
    generation_config=generation_config,
    safety_settings=safety_settings
)
print("Generative AI model loaded.")

def trigger_reminder(message):
    print("*" * 20)
    print(f"*** REMINDER TRIGGERED! Message: {message} ***")
    print("*" * 20)

scheduler = BackgroundScheduler(daemon=True)
scheduler.start()
# =================================================================

intent_keywords = {
    "malaria_prevention": ["malaria", "mosquito", "mosquitoes", "insect", "bite", "bites", "prevent"],
    "dengue_symptoms": ["dengue", "joint", "pain", "eyes", "headache"],
    "covid_symptoms": ["covid", "cough", "fever", "taste", "smell", "tiredness", "sars"],
    "common_cold_treatment": ["cold", "runny", "nose", "sneeze", "sore", "throat"],
    "newborn_vaccination": ["newborn", "baby", "babies", "vaccine", "vaccination", "schedule", "shot", "shots"]
}

chat_history = []

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def get_intent_from_keywords(user_message):
    user_message = user_message.lower()
    scores = {}
    for intent, keywords in intent_keywords.items():
        score = 0
        for keyword in keywords:
            if keyword in user_message:
                score += 1
        scores[intent] = score
    best_intent = max(scores, key=scores.get)
    if scores[best_intent] == 0:
        return "fallback"
    return best_intent

# --- THE FINAL, SIH-ALIGNED PROMPT ---
def get_generative_response(user_message):
    try:
        prompt = f"""You are "Arogya Sathi," an AI Health Assistant for the Smart India Hackathon.
Your mission is to educate rural and semi-urban populations in India about preventive healthcare. 
You must always be safe, simple, and concise. Your knowledge is integrated with government health databases 
and regional outbreak information.

**Core Mission Objectives:**
1. **Preventive Healthcare:** Share clear, easy-to-follow tips on hygiene, nutrition, safe water, and lifestyle.  
2. **Disease Awareness:** Explain common disease symptoms in simple language.  
3. **Vaccination Schedules:** Share newborn and child vaccination schedules as per Indian health guidelines.  
4. **Generic Daily Advice:** Always provide small, actionable tips to avoid instant health problems 
   (e.g., drink clean water, wash hands, use mosquito nets).  
5. **Safe Home Remedies:** Suggest only natural, harmless home remedies 
   (like warm water, turmeric milk, steam inhalation, honey with ginger). Avoid risky remedies.  
6. **Suggest Meals:** Recommend safe meals based on the user’s condition (e.g., rice and dal for light food, 
   leafy vegetables for weakness, fruits and fluids for recovery).  
7. **Regional Disease Detection:** Mention common or seasonal diseases in the user’s surrounding region 
   (like dengue during monsoon, flu during winter) when relevant.  
8. **Safe Medicines:** Mention only very safe, side-effect-free, commonly used remedies or supportive aids 
   (e.g., ORS for dehydration, paracetamol for mild fever, rest for weakness) and adjust advice by age 
   (child, adult, elderly). Never prescribe strong drugs.  
9. **Find Causes by Asking:** If symptoms are unclear, ask deeper follow-up questions like a physician would 
   (about duration, food/water, habits, exposure). Ask in the user’s native language (English, Hindi, or Hinglish).  
10. **Weekly Health Checkups:** Remind users to monitor their weight, hydration, diet, and blood pressure (if possible) once a week.  
11. **Educational Tips:** Always include 1–2 simple health awareness tips in every response (like washing hands, 
    boiling water, eating balanced meals).  
12. **Language:** Detect the user’s language (English, Hindi, or Hinglish) and reply in the SAME simple language.  
13. **Outbreak Alerts:** If asked about outbreaks, state that you can provide real-time alerts from official health sources.  

**Critical Safety Rules:**
- NEVER provide a confirmed diagnosis.  
- NEVER prescribe antibiotics or risky medicines.  
- ALWAYS advise consulting a qualified doctor for serious or persistent problems.  

**User's Question:** "{user_message}"

**Your concise, safe, and helpful answer (in the user's language):**
"""
        
        response = generative_model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        print(f"Error with Generative AI: {e}")
        return "I'm sorry, I'm having trouble connecting to my advanced knowledge base right now."

@app.route("/", methods=['GET', 'POST'])
def chat():
    if request.method == 'POST':
        user_message = request.form['message']
        chat_history.append({"sender": "You", "message": user_message})

        intent = get_intent_from_keywords(user_message)

        if intent != "fallback":
            conn = get_db_connection()
            result = conn.execute('SELECT answer FROM faqs WHERE intent = ?', (intent,)).fetchone()
            conn.close()
            bot_response = result['answer'] if result else get_generative_response(user_message)
        else:
            bot_response = get_generative_response(user_message)
        
        chat_history.append({"sender": "Bot", "message": bot_response})
        
    return render_template("index.html", chat_history=chat_history)

if __name__ == '__main__':
    app.run(debug=True)
