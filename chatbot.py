from flask import Flask, request, jsonify, send_from_directory, session
from flask_cors import CORS
from dotenv import load_dotenv
import requests as req
import os
import uuid
import time

from db import (get_products_with_fallback, get_trending_products,
                get_sale_products, get_best_sellers, get_featured_products,
                get_similar_products)
from intent import extract_intent, STORE_INFO

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

app = Flask(__name__)
CORS(app)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "ifi-dev-secret-2026")

MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")
SESSION_TIMEOUT = 1800  # 30 minutes
sessions_store = {}


def get_session_id():
    if "session_id" not in session:
        session["session_id"] = str(uuid.uuid4())
    return session["session_id"]


def get_session_data():
    sid = get_session_id()
    now = time.time()
    expired = [k for k, v in sessions_store.items() if now - v["last_active"] > SESSION_TIMEOUT]
    for k in expired:
        del sessions_store[k]
    if sid not in sessions_store:
        sessions_store[sid] = {
            "history": [],
            "intent": {"category": None, "max_price": None, "min_price": None, "name": None},
            "last_active": now
        }
    else:
        sessions_store[sid]["last_active"] = now
    return sessions_store[sid]


def call_mistral(prompt):
    response = req.post(
        "https://api.mistral.ai/v1/chat/completions",
        headers={"Authorization": f"Bearer {MISTRAL_API_KEY}", "Content-Type": "application/json"},
        json={"model": "mistral-large-latest", "messages": [{"role": "user", "content": prompt}]}
    )
    result = response.json()
    if "choices" in result:
        return result["choices"][0]["message"]["content"]
    print("Mistral Error:", result)
    return None


def ask_shopping_assistant(query):
    session_data = get_session_data()
    last_known_intent = session_data["intent"]

    intent = extract_intent(query)

    history_text = ""
    for turn in session_data["history"][-6:]:
        history_text += f"{turn['role']}: {turn['content']}\n"

    # Name handling
    if intent.get("special") == "name":
        name = intent["name"]
        session_data["intent"]["name"] = name
        reply = f"Nice to meet you, {name}! 😊 What are you looking for today?"
        session_data["history"].append({"role": "user", "content": query})
        session_data["history"].append({"role": "assistant", "content": reply})
        return {"reply": reply, "products": [], "similar": []}

    # Store info handling
    if intent.get("special") in ["about", "contact", "vendor", "services", "standards"]:
        info = STORE_INFO[intent["special"]]
        prompt = f"""You are a friendly assistant for IFI Lifestyle store.
Customer asked: "{query}"
Information: {info}
Reply warmly in 2-3 sentences. Be conversational."""
        reply = call_mistral(prompt) or info
        session_data["history"].append({"role": "user", "content": query})
        session_data["history"].append({"role": "assistant", "content": reply})
        return {"reply": reply, "products": [], "similar": []}

    # Special product queries
    products = []
    similar = []
    special_label = ""
    used_fallback = False

    if intent.get("special") == "trending":
        products = get_trending_products(limit=6)
        special_label = "trending"
    elif intent.get("special") == "sale":
        products = get_sale_products(limit=6)
        special_label = "on sale"
    elif intent.get("special") == "best_sellers":
        products = get_best_sellers(limit=6)
        special_label = "best sellers"
    elif intent.get("special") == "featured":
        products = get_featured_products(limit=6)
        special_label = "featured"
    else:
        # Category + price with carry-over
        if intent["category"] is None and last_known_intent.get("category"):
            intent["category"] = last_known_intent["category"]
        if intent["max_price"] is None and intent["min_price"] is None:
            if last_known_intent.get("max_price") or last_known_intent.get("min_price"):
                intent["max_price"] = last_known_intent.get("max_price")
                intent["min_price"] = last_known_intent.get("min_price")

        if intent["category"] is not None:
            session_data["intent"]["category"] = intent["category"]
        if intent["max_price"] is not None or intent["min_price"] is not None:
            session_data["intent"]["max_price"] = intent["max_price"]
            session_data["intent"]["min_price"] = intent["min_price"]

        products, used_fallback = get_products_with_fallback(
            category=intent["category"],
            max_price=intent["max_price"],
            min_price=intent["min_price"],
            limit=6
        )

        # Get similar products for first result
        if products and intent["category"]:
            similar = get_similar_products(
                category=intent["category"],
                exclude_slug=products[0]["slug"],
                limit=4
            )

    customer_name = session_data["intent"].get("name", "")
    name_line = f"The customer's name is {customer_name}. Use their name naturally." if customer_name else ""

    if not products:
        reply = "I couldn't find matching products right now. Try a different category or price range, or browse our trending items!"
        session_data["history"].append({"role": "user", "content": query})
        session_data["history"].append({"role": "assistant", "content": reply})
        return {"reply": reply, "products": [], "similar": []}

    product_list_text = "\n".join([
        f"- {p['name']} ({p['brand']}) — Rs {p['final_price']}"
        for p in products
    ])

    fallback_note = ""
    if used_fallback:
        fallback_note = "No exact price match was found so these are the closest alternatives. Mention this briefly and warmly."

    prompt = f"""You are a friendly shopping assistant for IFI Lifestyle (ifilifestyle.com), a Pakistani lifestyle marketplace.
Reply in 1-2 short friendly sentences ONLY. Never explain your reasoning. Never say meta things.
{name_line}

Previous conversation:
{history_text}

Customer said: "{query}"
{fallback_note}

Available products ({special_label if special_label else 'matching search'}):
{product_list_text}

Write a warm 1-2 sentence reply. Never mention prices."""

    reply_text = call_mistral(prompt) or "Here's what I found for you!"

    session_data["history"].append({"role": "user", "content": query})
    session_data["history"].append({"role": "assistant", "content": reply_text})

    return {"reply": reply_text, "products": products, "similar": similar}


@app.route("/")
def home():
    return send_from_directory("templates", "index.html", mimetype="text/html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json()
    user_message = data.get("message", "")
    if not user_message:
        return jsonify({"error": "No message"}), 400
    result = ask_shopping_assistant(user_message)
    return jsonify(result)


@app.route("/complaint", methods=["POST"])
def complaint():
    data = request.get_json()
    name = data.get("name", "")
    email = data.get("email", "")
    complaint_type = data.get("type", "")
    subject = data.get("subject", "")
    message_text = data.get("message", "")

    print(f"\n--- NEW MESSAGE ---")
    print(f"Name: {name}")
    print(f"Email: {email}")
    print(f"Type: {complaint_type}")
    print(f"Subject: {subject}")
    print(f"Message: {message_text}")
    print(f"------------------\n")

    return jsonify({"status": "sent"})


@app.route("/reset", methods=["POST"])
def reset():
    sid = get_session_id()
    if sid in sessions_store:
        del sessions_store[sid]
    return jsonify({"status": "reset"})


if __name__ == "__main__":
    app.run(debug=False, port=5000)