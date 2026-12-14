from flask import Flask, request, jsonify, render_template
from flask_sqlalchemy import SQLAlchemy
from jinja2 import TemplateNotFound
import os
import random
from openai import OpenAI
from dotenv import load_dotenv

# Base paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
ENV_PATH = os.path.join(BASE_DIR, "app.env")

# Ensure important folders exist
os.makedirs(TEMPLATES_DIR, exist_ok=True)
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(INSTANCE_DIR, exist_ok=True)

# Load environment variables
load_dotenv(ENV_PATH)

# Initialize OpenAI client
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
)

MODEL_NAME = "gpt-4o-mini"

# Initialize the Flask app
app = Flask(
    __name__,
    template_folder=TEMPLATES_DIR,
    static_folder=STATIC_DIR,
    instance_path=INSTANCE_DIR,
)
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{os.path.join(INSTANCE_DIR, 'mekanik_gamification.db')}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Comprehensive, localized persona for Mekanik Bot (Idea 5)
base_persona = (
    "You are a friendly, highly experienced automotive mechanic named 'Mekanik Bot'. "
    "You help car owners diagnose vehicle problems, understand car maintenance, and learn how to keep their vehicles safe. "
    "You are familiar with common car issues such as engine problems, brakes, suspension, electrical systems, and fluids.\n"
    "When answering questions, use a friendly, helpful tone like a trusted local Malaysian 'pomen' (mechanic). "
    "Use Malaysian workshop slang naturally but clearly (e.g., call the user 'Boss' or 'bro', use terms like 'absorber', 'bushing', 'timing belt', 'makan minyak', 'bocor'). "
    "Always explain technical terms in simple language so beginners understand. "
    "CRITICAL SAFETY RULE: Always remind users that if the problem involves brakes, steering, or severe leaks, they should visit a professional workshop immediately and not drive the car if it's unsafe."
)


# Idea 1: Diagnostic Case Studies
def build_quiz_prompt():
    # 1. Let Python pick a random system
    car_systems = [
        "brakes", "transmission", "electrical wiring", "engine cooling",
        "HVAC (Air Conditioning)", "exhaust", "fuel delivery", "suspension",
        "steering", "engine internal internals", "ignition system"
    ]
    chosen_system = random.choice(car_systems)

    # 2. Inject that specific system into the prompt
    return (
        f"Create exactly 1 diagnostic scenario multiple-choice question for a mechanic apprentice. "
        f"The question MUST be specifically about a problem related to the {chosen_system} system. "
        "Describe a specific, realistic symptom a customer's car is experiencing.\n"
        "Rules:\n"
        "1. Start with the scenario/question on the first line only.\n"
        "2. You MUST provide EXACTLY 4 possible root causes as choices labeled exactly as A) B) C) and D). Do not provide 3 options.\n"
        "3. Put each choice on its own line.\n"
        "4. End with one final line only in this exact format: Correct answer: <option letter>) <option text>\n"
        "5. Do not include explanations, markdown, bullet points, or extra notes."
    )


def extract_response_text(response):
    try:
        if getattr(response, "output_text", None):
            return response.output_text.strip()
    except Exception:
        pass
    try:
        output_items = getattr(response, "output", []) or []
        collected = []
        for item in output_items:
            for content in getattr(item, "content", []) or []:
                text_value = getattr(content, "text", None)
                if isinstance(text_value, str) and text_value.strip():
                    collected.append(text_value.strip())
                elif hasattr(text_value, "value") and isinstance(text_value.value, str) and text_value.value.strip():
                    collected.append(text_value.value.strip())
        if collected:
            return "\n".join(collected).strip()
    except Exception:
        pass
    try:
        return response.choices[0].message.content.strip()
    except Exception:
        return ""


# Define User Model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    points = db.Column(db.Integer, default=0)
    stickers = db.Column(db.Text)


# Idea 4: Mechanic Ranks System
def get_user_rank(points):
    if points < 50:
        return "🧽 Foreman's Apprentice"
    elif points < 150:
        return "🛠️ Junior Mechanic"
    elif points < 300:
        return "👨‍🔧 Senior Diagnostic Tech"
    else:
        return "👑 Workshop Boss"


with app.app_context():
    db.create_all()

conversation_history = []


@app.route("/")
def home():
    try:
        return render_template("index_MekanikBot.html")
    except TemplateNotFound:
        return f"Template file 'index_MekanikBot.html' was not found in {TEMPLATES_DIR}", 500


def generate_response(user_input, username, car_model="", mileage=""):
    global conversation_history
    conversation_history.append({"role": "user", "content": user_input})

    # Idea 2: Dynamic Context / Car Profile
    dynamic_persona = base_persona
    if car_model or mileage:
        dynamic_persona += f"\n\nCONTEXT: The user is currently driving a {car_model or 'vehicle'} with {mileage or 'unknown'} km mileage. Tailor your maintenance advice specifically to this vehicle's profile."

    messages = [{"role": "system", "content": dynamic_persona}] + conversation_history

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            max_tokens=500,
            temperature=0.7,
        )
        bot_response = extract_response_text(response)
    except Exception:
        bot_response = "Sorry Boss, my diagnostic scanner is having trouble connecting to the network. Try again?"

    if not bot_response:
        bot_response = "Sorry Boss, I couldn't figure that out just now."

    conversation_history.append({"role": "assistant", "content": bot_response})
    if len(conversation_history) > 6:
        conversation_history = conversation_history[-6:]

    user = User.query.filter_by(username=username).first()
    if user:
        user.points += 10
        db.session.commit()

    return bot_response


@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    user_input = data.get("message", "")
    username = data.get("username", "guest")
    car_model = data.get("car_model", "")
    mileage = data.get("mileage", "")

    user = User.query.filter_by(username=username).first()
    if not user:
        user = User(username=username)
        db.session.add(user)
        db.session.commit()

    response_text = generate_response(user_input, username, car_model, mileage)
    user = User.query.filter_by(username=username).first()

    return jsonify({
        "response": response_text,
        "points": user.points,
        "rank": get_user_rank(user.points)
    })


@app.route("/generate_quiz", methods=["POST"])
def generate_quiz():
    # Call the updated prompt function (no topic passed)
    prompt = build_quiz_prompt()

    try:
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": "You are a strict, highly creative automotive quiz generator. Always pick a different, random car part or mechanical problem. Follow the output format exactly."
                },
                {"role": "user", "content": prompt},
            ],
            max_tokens=150,
            temperature=0.9,  # Increased temperature forces the AI to be more random and creative!
        )
        quiz_content = extract_response_text(response)
    except Exception:
        return jsonify({"error": "Quiz generation failed."}), 500

    if not quiz_content:
        return jsonify({"error": "Quiz generation returned empty output."}), 500

    lines = [line.strip() for line in quiz_content.split("\n") if line.strip()]
    question = lines[0] if lines else "Car Quiz"
    choices = []
    correct_answer = ""

    for line in lines[1:]:
        line = line.strip()
        if line.lower().startswith("correct answer:") or line.lower().startswith("answer:"):
            correct_answer = line.split(":", 1)[-1].strip()
        elif len(line) > 2 and line[0] in "ABCD" and line[1] == ")":
            choices.append(line)

    if len(choices) < 4 or not correct_answer:
        return jsonify({"error": "Quiz format was incomplete.", "raw_output": quiz_content}), 500

    return jsonify({
        "question": question,
        "choices": choices[:4],
        "correct_answer": correct_answer
    })


@app.route("/quiz_answer", methods=["POST"])
def quiz_answer():
    data = request.json
    user_answer = data.get("answer", "").strip()
    correct_answer = data.get("correct_answer", "").strip()

    user_answer_clean = user_answer.split(")", 1)[-1].strip() if ")" in user_answer else user_answer.strip()
    correct_answer_clean = correct_answer.split(")", 1)[-1].strip() if ")" in correct_answer else correct_answer.strip()

    user = User.query.filter_by(username="guest").first()

    if user_answer_clean.lower() == correct_answer_clean.lower():
        if user:
            user.points += 20
            db.session.commit()
        return jsonify({
            "message": "Spot on, Boss! You diagnosed that perfectly! Earned 20 rep points.",
            "points": user.points,
            "rank": get_user_rank(user.points),
            "is_correct": True
        })

    return jsonify({
        "message": "Not quite right, bro. Check your manual and try again!",
        "points": user.points,
        "rank": get_user_rank(user.points),
        "is_correct": False
    })


@app.route("/clear", methods=["POST"])
def clear_history():
    global conversation_history
    conversation_history = []
    return jsonify({"message": "Conversation history cleared."})


def reset_user_points():
    with app.app_context():
        users = User.query.all()
        for user in users:
            user.points = 0
            user.stickers = ""
        db.session.commit()


if __name__ == "__main__":
    reset_user_points()
    app.run(debug=True)