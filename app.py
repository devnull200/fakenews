import os
import json

from dotenv import load_dotenv

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_sqlalchemy import SQLAlchemy

from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    logout_user,
    login_required,
    current_user
)

from google import genai
from google.genai import types

# ====================================
# CONFIG
# ====================================

load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ====================================
# LOGIN MANAGER
# ====================================

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

# ====================================
# GEMINI
# ====================================

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

MODEL = "gemini-2.5-flash"

# ====================================
# USER MODEL
# ====================================

class User(UserMixin, db.Model):

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    username = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(100),
        nullable=False
    )

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ====================================
# FACT CHECK
# ====================================

def verify_claim(claim_text):

    grounding_tool = types.Tool(
        google_search=types.GoogleSearch()
    )

    prompt = f"""
You are a professional fake news detector.

Verify this claim using Google Search.

Claim:
{claim_text}

Return ONLY JSON.

{{
    "verdict":"REAL|FAKE|MISLEADING|UNVERIFIED",
    "confidence":95,
    "reason":"Detailed explanation",
    "sources":[
        "source1",
        "source2"
    ]
}}
"""

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[grounding_tool],
            temperature=0.2
        )
    )

    text = response.text.strip()

    text = text.replace("```json", "")
    text = text.replace("```", "")

    try:
        return json.loads(text)

    except:

        return {
            "verdict": "UNVERIFIED",
            "confidence": 0,
            "reason": text,
            "sources": []
        }

# ====================================
# ROUTES
# ====================================

@app.route("/")
def home():
    return redirect(url_for("login"))

# ====================================
# REGISTER
# ====================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        existing = User.query.filter_by(
            username=username
        ).first()

        if existing:
            flash("Username already exists")
            return redirect(url_for("register"))

        user = User(
            username=username,
            password=password
        )

        db.session.add(user)
        db.session.commit()

        flash("Account created successfully")
        return redirect(url_for("login"))

    return render_template("register.html")

# ====================================
# LOGIN
# ====================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        user = User.query.filter_by(
            username=username,
            password=password
        ).first()

        if user:

            login_user(user)

            return redirect(
                url_for("dashboard")
            )

        flash("Invalid credentials")

    return render_template("login.html")

# ====================================
# DASHBOARD
# ====================================

@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():

    result = None

    if request.method == "POST":

        claim = request.form["claim"]

        result = verify_claim(claim)

    return render_template(
        "dashboard.html",
        result=result,
        username=current_user.username
    )

# ====================================
# LOGOUT
# ====================================

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return redirect(url_for("login"))

# ====================================
# MAIN
# ====================================

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(
        debug=True
    )