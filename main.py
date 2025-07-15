import pathlib
from flask import Flask, render_template, redirect, url_for, request, flash, send_file, session,jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, DateTime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin, login_user, LoginManager, login_required, current_user, logout_user
import requests
from datetime import datetime
from forms import *
import io
import time
import random
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from apscheduler.schedulers.background import BackgroundScheduler
from functools import wraps
from google_auth_oauthlib.flow import Flow
import os
from dotenv import load_dotenv
from openai import OpenAI
from reportlab.lib.utils import simpleSplit
import re
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas
from reportlab.lib.utils import simpleSplit
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from typing import List, Dict, Any
from newspaper import Article
from newspaper.article import ArticleException
import traceback





load_dotenv()
openai_apikey=os.environ.get("OPENAI_KEY")
client = OpenAI(api_key=openai_apikey)


current_date = datetime.now().date().day
current_month = datetime.now().month
current_year = datetime.now().year

days = ["Sunday","Monday","Tuesday","Wednesday","Thursday","Friday","Saturday"]
months = ["January","February","March","April","May","June","July","August","September","October","November","December"]
now = datetime.now()
formatted_date = f"{days[now.weekday()]}, {now.day} {months[now.month - 1]} {now.year}"


genre_list = [
    "startup",
    "startups"
    "Technology",
    "ai",
    "software",
    "business",
    "innovation",
    "finance",
    "world",
    "Sustainability "
]

def requires_plan(required_plan):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("You must log in to access this page.", "warning")
                return redirect(url_for('signin_page'))
            if current_user.subscription_plan != required_plan:
                flash("Upgrade your plan to access this feature.", "warning")
                return redirect(url_for('subscribe'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def requires_any_plan(*allowed_plans):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("You must log in to access this page.", "warning")
                return redirect(url_for('signin_page'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")  

GOOGLE_CLIENT_ID=os.environ.get("GOOGLE_CLIENT_ID")
client_secrets_file=os.path.join(pathlib.Path(__file__).parent,"client_secret_762313127474-7hfsu2iacq6iacq5j0dm2pgc8k49s1ab.apps.googleusercontent.com.json")
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
flow=Flow.from_client_secrets_file(client_secrets_file=client_secrets_file,scopes=["https://www.googleapis.com/auth/userinfo.profile","https://www.googleapis.com/auth/userinfo.email","openid"],redirect_uri="http://127.0.0.1:5000/callback")

class BlogBase(DeclarativeBase): pass
class UserBase(DeclarativeBase): pass
class FeedbackBase(DeclarativeBase): pass

app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql+psycopg2://wolfie_user:Gowtham$$4@localhost:5432/wolfie_db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

@login_manager.unauthorized_handler
def unauthorized_callback():
    flash("You must log in to access this page.", "warning")
    return redirect(url_for('signin_page'))

# ---------- Models ----------
class Blog(db.Model):
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    genre:Mapped[str]=mapped_column(String,nullable=False)
    title: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=False)
    content:Mapped[str]=mapped_column(String,nullable=True)
    image: Mapped[str] = mapped_column(String, nullable=True)
    url:Mapped[str]=mapped_column(String,nullable=True)
    date: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[int] = mapped_column(Integer, nullable=False)
    year: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    def __repr__(self):
        return f"<Blog {self.title}>"

class User(UserMixin, db.Model):
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    first_name: Mapped[str] = mapped_column(String, nullable=False)
    last_name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    password: Mapped[str] = mapped_column(String, nullable=False)
    subscription_plan: Mapped[str] = mapped_column(String, default="Free")
    subscription_date: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    downloads_count: Mapped[int] = mapped_column(Integer, nullable=True)
    free_usage_date: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    auth_provider:Mapped[str]=mapped_column(String,nullable=False)


    def __repr__(self):
        return f"<User {self.email}>"

class FeedBackReview(db.Model):
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False)
    rating: Mapped[str] = mapped_column(String, nullable=False)
    feedback: Mapped[str] = mapped_column(String, nullable=False)

    def __repr__(self):
        return f"<feedback {self.rating}>"
    
class FollowUp(db.Model):
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    followQuestion:Mapped[str]=mapped_column(String,nullable=False)
    answer:Mapped[str]=mapped_column(String,nullable=False)

class Idea(db.Model):
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    idea:Mapped[str]=mapped_column(String,nullable=False)
    words:Mapped[str]=mapped_column(String,nullable=False)


# ---------- DB Initialization ----------
with app.app_context():
       db.create_all()




def process_article(text):
    # Count words
    word_count = len(text.strip().split())
    
    if word_count < 70:
        prompt = (
            "Explain the following article in detail as much as possible."
            " Remove any lines about the website, subscriptions, or ads.\n\n"
            + text
        )
    else:
        prompt = (
            "Summarize this article."
            " Remove any lines about the website, author, subscriptions, or ads.\n\n"
            + text
        )
    
    # Call GPT-3.5 Turbo
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a helpful summarizer and explainer."},
            {"role": "user", "content": prompt}
        ]
    )
    
    return response.choices[0].message.content.strip()

def fetch_and_store_blogs():   
  with app.app_context():
       for genre in genre_list:
            api_key = os.environ.get("GNEWS_API")
            g_news_url = "https://gnews.io/api/v4/search"

            # GNews params
            params = {
                "q": genre,
                "lang": "en",
                "max": 10,
                "token": api_key
            }

            # Fetch GNews articles
            response = requests.get(url=g_news_url, params=params)
            gnews_articles = []
            if response.status_code == 200:
                startup_json = response.json()
                for article in startup_json.get("articles", []):
                    gnews_articles.append({
                        "title": article.get("title"),
                        "description": article.get("description") or "No description available.",
                        "image": article.get("image") or "",
                        "url": article.get("url") or ""
                    })
            else:
                print("Error fetching GNews:", response.status_code, response.text)

            time.sleep(1)
            
            all_articles = gnews_articles

            for article in all_articles:
                title = article.get("title")
                description = article.get("description")
                image = article.get("image")
                url = article.get("url")

                if not title or not url:
                    print(f"Skipping article with missing title or URL: {article}")
                    continue

                try:
                    if Blog.query.filter_by(title=title).first():
                        continue

                    try:
                        article_obj = Article(
                            url,
                            browser_user_agent=(
                                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                                'AppleWebKit/537.36 (KHTML, like Gecko) '
                                'Chrome/124.0.0.0 Safari/537.36'
                            ),
                            timeout=20
                        )
                        article_obj.download()
                        article_obj.parse()
                        content = process_article(article_obj.text)

                    except ArticleException as e:
                        print(f"[ArticleException] Failed to process URL {url}: {e}")
                        continue  # Skip this article

                    except Exception as e:
                        print(f"[Unexpected Article Error] URL {url}: {e}")
                        traceback.print_exc()
                        continue

                    try:
                        new_blog = Blog(
                            title=title,
                            genre=genre,
                            description=description,
                            content=content,
                            image=image,
                            date=current_date,
                            month=current_month,
                            year=current_year,
                            timestamp=datetime.utcnow(),
                            url=url
                        )
                        db.session.add(new_blog)
                        db.session.commit()
                        print(f"Article saved: {title}")

                    except Exception as e:
                        print(f"[DB Error] Could not save article '{title}': {e}")
                        traceback.print_exc()
                        db.session.rollback()

                except Exception as e:
                    print(f"[Critical Error] While handling article '{title}': {e}")
                    traceback.print_exc()


def format_analysis(raw_text: str) -> str:
    if not raw_text or not raw_text.strip():
        return ""
    
    lines = raw_text.splitlines()
    formatted_lines = []
    in_list = False
    in_code_block = False
    
    for line in lines:
        stripped = line.strip()
        
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            formatted_lines.append(line)
            continue
        
        if in_code_block:
            formatted_lines.append(line)
            continue
        
        # Remove bold and italics markers
        stripped = re.sub(r'\*\*(.*?)\*\*', r'\1', stripped)
        stripped = re.sub(r'\*(.*?)\*', r'\1', stripped)
        
        if re.match(r'^#{1,6}\s+', stripped):
            header_text = re.sub(r'^#{1,6}\s+', '', stripped).strip()
            header_text = re.sub(r':\s*$', '', header_text)
            formatted_lines.append(header_text)
            in_list = False
        
        elif re.match(r'^-{3,}$', stripped) or re.match(r'^={3,}$', stripped):
            formatted_lines.append("\n---\n")
            in_list = False
        
        elif re.match(r'^[-*+]\s+', stripped) or re.match(r'^\d+\.\s+', stripped):
            if not in_list:
                in_list = True
                formatted_lines.append("")
            stripped = re.sub(r':\s*$', '', stripped)
            formatted_lines.append(stripped)
        
        elif not stripped:
            in_list = False
            formatted_lines.append("")
        
        else:
            in_list = False
            stripped = re.sub(r':\s*$', '', stripped)
            formatted_lines.append(stripped)
    
    formatted_text = "\n".join(formatted_lines)
    formatted_text = re.sub(
        r'\.\s*$', 
        '.\n\n', 
        formatted_text, 
        flags=re.MULTILINE
    )

    formatted_text = re.sub(r'\n{3,}', '\n\n', formatted_text)
    
    return formatted_text.strip()


def _clean_content(content: str) -> str:
    return re.sub(r"\n{2,}", "\n\n", content.strip())

def _add_spacing_between_competitors(text: str) -> str:
    lines = text.splitlines()
    new_lines = []
    for line in lines:
        if re.match(r"- Competitor \d+:?", line):
            if new_lines:
                new_lines.append("")
        new_lines.append(line)
    return "\n".join(new_lines)

def split_sections(content_text: str) -> List[Dict[str, Any]]:
    if not content_text or not content_text.strip():
        return [{
            "section": "Empty Content",
            "content": "No content available",
            "section_number": 1,
            "word_count": 0
        }]

    header_patterns = [
        r"^(\d+)\.\s+(\*\*.*?\*\*|[A-Z][^\n:]*)[:\-]?",                        
        r"^(Followup|Comparative Analysis|Executive Summary|Idea name in short)"
    ]

    matches = []
    for pattern in header_patterns:
        matches.extend(re.finditer(pattern, content_text, re.MULTILINE))

    matches = sorted(matches, key=lambda x: x.start())

    sections = []

    if not matches:
        cleaned = _clean_content(content_text.strip())
        spaced = _add_spacing_between_competitors(cleaned)
        return [{
            "section": "Full Analysis",
            "content": spaced,
            "section_number": 1,
            "word_count": len(spaced.split())
        }]

    for i, match in enumerate(matches):
        if len(match.groups()) >= 2:
            number = match.group(1).strip()
            title = match.group(2).strip()
            section_title = f"{number} {title}"
        else:
            section_title = match.group(1).strip()

        start_index = match.end()
        end_index = matches[i + 1].start() if i + 1 < len(matches) else len(content_text)
        section_content = content_text[start_index:end_index].strip()
        section_content = _clean_content(section_content)
        section_content = _add_spacing_between_competitors(section_content)

        sections.append({
            "section": section_title,
            "content": section_content,
            "section_number": i + 1,
            "word_count": len(section_content.split())
        })

    return sections







@app.route("/")
def home_page():
    return render_template('home_page.html', logged_in=current_user.is_authenticated, year=datetime.now().year)

@app.route("/signin", methods=['GET', 'POST'])
def signin_page():
    signin_form = SignIn()
    if signin_form.validate_on_submit():
        user = db.session.execute(
            db.select(User).where(User.email == signin_form.email.data)
        ).scalar()
        if not user:
            flash("Email does not exist. Please try again!", "danger")
            return redirect(url_for('signin_page'))
        elif not check_password_hash(user.password, signin_form.password.data):
            flash("Password incorrect, please try again!", "danger")
            return redirect(url_for('signin_page'))
        else:
            flash("Login successful 🎉", "success")
            login_user(user)
            return redirect(url_for('home_page'))
    return render_template('signin.html', form=signin_form)


@app.route("/login/google")
def login_google():
    authorization_url, state = flow.authorization_url()
    session["state"] = state
    return redirect(authorization_url)


@app.route("/callback")
def callback():
    flow.fetch_token(authorization_response=request.url)

    if not session["state"] == request.args.get("state"):
        flash("State mismatch. Please try again.", "danger")
        return redirect(url_for("signin_page"))

    credentials = flow.credentials
    userinfo_response = requests.get(
        "https://www.googleapis.com/oauth2/v1/userinfo",
        params={"alt": "json"},
        headers={"Authorization": f"Bearer {credentials.token}"}
    )

    if userinfo_response.status_code != 200:
        flash("Failed to fetch user info.", "danger")
        return redirect(url_for("signin_page"))

    user_info = userinfo_response.json()
    email = user_info["email"]
    first_name = user_info.get("given_name", "Google")
    last_name = user_info.get("family_name", "User")

    user = db.session.execute(
        db.select(User).where(User.email == email)
    ).scalar()

    if not user:
        random_password = generate_password_hash(
            os.urandom(12).hex(),
            method='pbkdf2:sha256',
            salt_length=16
        )
        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=random_password,
            subscription_plan="Free",
            subscription_date=datetime.utcnow(),
            downloads_count=0,
            auth_provider="Google"
        )
        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Logged in with Google 🎉", "success")
        return redirect(url_for("home_page"))
    
    if user:
        flash("You had Created the account locally so login","danger")
        return redirect(url_for('signin_page'))


@app.route("/signup", methods=["GET", "POST"])
def signup_page():
    form = SignUp()
    if request.method == "POST":
        otp_step = request.form.get("otp_step")

        if otp_step == "send":
            if not (
                form.first_name.data and
                form.last_name.data and
                form.email.data and
                form.password.data
            ):
                return jsonify({
                    "status": "error",
                    "message": "Please fill all required fields."
                }), 400

            if User.query.filter_by(email=form.email.data).first():
                return jsonify({"status": "email_exists"}), 400

            otp = str(random.randint(10000, 99999))
            otp_code = render_template('otp.html', otp=otp, year=current_year)
            message = Mail(
                from_email='varalaxminarsimha@gmail.com',
                to_emails=form.email.data,
                subject='OTP CODE',
                html_content=otp_code
            )
            try:
                sg = SendGridAPIClient(os.environ.get("SENDGRID_API_KEY"))
                response = sg.send(message)
                print(f"Email sent! Status Code: {response.status_code}")
            except Exception as e:
                print(f"Email send failed: {e}")
                return jsonify({"status": "error", "message": "OTP sending failed."}), 500

            session["signup_otp"] = otp
            session["signup_email"] = form.email.data
            session["signup_first_name"] = form.first_name.data
            session["signup_last_name"] = form.last_name.data
            session["signup_password"] = form.password.data

            print(f"DEBUG OTP: {otp}")

            return jsonify({"status": "otp_sent"}), 200

        elif otp_step == "verify":
            otp_input = form.otp.data
            expected_otp = session.get("signup_otp")
            expected_email = session.get("signup_email")
            first_name = session.get("signup_first_name")
            last_name = session.get("signup_last_name")
            raw_password = session.get("signup_password")

            if not otp_input or otp_input != expected_otp:
                return jsonify({"status": "invalid_otp"}), 400

            hashed_password = generate_password_hash(
                raw_password,
                method='pbkdf2:sha256',
                salt_length=16
            )

            new_user = User(
                first_name=first_name,
                last_name=last_name,
                email=expected_email,
                password=hashed_password,
                subscription_plan="Free",
                subscription_date=datetime.utcnow(),
                downloads_count=0,
                auth_provider="Local"
            )

            db.session.add(new_user)
            db.session.commit()
            session.pop("signup_otp", None)
            session.pop("signup_email", None)
            session.pop("signup_first_name", None)
            session.pop("signup_last_name", None)
            session.pop("signup_password", None)

            flash("Account created successfully! Please sign in.", "success")
            return jsonify({"status": "otp_verified"}), 200

        return jsonify({"status": "error", "message": "Invalid step."}), 400

    return render_template("signup.html", form=form)

@app.route("/feedback", methods=['GET', 'POST'])
def feedback():
    feedback_form = FeedBack()
    if feedback_form.validate_on_submit():
        add_feedback = FeedBackReview(name=feedback_form.name.data,email=feedback_form.email.data,rating=feedback_form.rating.data,feedback=feedback_form.feedback.data)
        db.session.add(add_feedback)
        db.session.commit()
        flash("Feedback successfully submitted 🎉", "success")
        return redirect(url_for('home_page'))
    return render_template('feedback.html', form=feedback_form, logged_in=current_user.is_authenticated, year=datetime.now().year)

@app.route("/subscribe", methods=['GET', 'POST'])
def subscribe():
    if request.method == 'POST':
        selected_plan = request.form.get("plan")
        if selected_plan in ["Free","Starter","Pro","Elite"]:
            current_user.subscription_plan = selected_plan
            db.session.commit()
            if selected_plan in ["Starter","Pro","Elite"]:
                current_user.subscription_date=datetime.utcnow()
                current_user.downloads_count=0
                db.session.commit()
                flash(f"Subscription upgraded to {selected_plan} 🎉", "success")
            return redirect(url_for('home_page'))
        else:
            flash("Invalid plan selected.", "danger")
    return render_template('subscription.html', logged_in=current_user.is_authenticated, year=datetime.now().year)


@app.route("/wolfieai", methods=['GET', 'POST'])
def wolfieai():
    text_box_form = ValidatorForm()
    if text_box_form.validate_on_submit():
        selected_words = text_box_form.reportlength.data
        idea=text_box_form.textbox.data
        plan = current_user.subscription_plan
        now = datetime.utcnow()
        can_generate = False

        if plan == "Free":
            if current_user.free_usage_date and current_user.free_usage_date.month == now.month and current_user.free_usage_date.year == now.year:
                flash("You have already used your free generation this month.", "warning")
                return redirect(url_for('home_page'))
            if selected_words in ["300", "500", "700"]:
                can_generate = True
            else:
                flash("Invalid selection for Free plan.", "danger")
                return redirect(url_for('wolfieai'))
            
        if plan == "Starter":
            if selected_words == "300":
                can_generate = True
            else:
                flash("Starter plan only supports 300 words reports.", "danger")
                return redirect(url_for('wolfieai'))

        if plan == "Pro":
            if selected_words in ["300", "500"]:
                can_generate = True
            else:
                flash("Pro plan supports 300 and 500 words reports.", "danger")
                return redirect(url_for('wolfieai'))

        if plan == "Elite":
            can_generate = True

        if can_generate:
            completion = client.chat.completions.create(model="gpt-4o", messages=[
                    {"role": "system", "content": "You are a professional classifier."},
                    {"role": "user", "content": f"Determine if the text describes a startup or a business idea.If yes, respond only with Yes.If no, respond only with No.Text:{idea}"}])
            response=completion.choices[0].message.content
            if response.lower()=='no':
                flash("Oops! That input doesn’t seem to be an idea. Could you please try again? Give detailed overview of idea","danger")
                return redirect(url_for('wolfieai'))
            else:
                user_idea=Idea(idea=idea,words=selected_words)
                db.session.add(user_idea)
                db.session.commit()
                if plan == "Free":
                   current_user.free_usage_date = now
                   db.session.commit()
                completion = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {
            "role": "system",
            "content": (
                "You are a world-class startup analyst, venture capitalist, product strategist, "
                "and AI expert — all in one. Your task is to analyze and validate business ideas "
                "with rigorous, evidence-based thinking and actionable recommendations."
            )
        },
        {
            "role": "user",
            "content": f"""
I have a business idea. Your job is to analyze and validate it comprehensively across the following 11 categories:


1. **Market Demand** – Is there proven demand or early signals of interest? Provide supporting data or examples.
2. **Competitive Landscape** – Who are the top two competitors? What are their strengths and weaknesses(in short and donot use numbers like 1,2etc for subheading)
3. **Unique Selling Proposition (USP)** – What makes this idea different and defensible?
4. **Monetization Potential** – What revenue streams are most viable and scalable?
5. **Feasibility** – Is this technically and legally feasible? What resources would be needed to build it?
6. **Growth Potential** – How scalable is this idea regionally and globally?
7. **Ideal Customer Personas** – Describe target customers and their core pain points.
8. **Early Validation Methods** – What are the fastest, lowest-cost ways to test this idea? Recommend MVP approaches, tools, and platforms.
9. **Key Metrics to Track** – After MVP launch, what metrics should be measured to assess traction?
10. **Final Verdict** – Give honest validation score out of 10. Recommend whether to pursue, pivot, or discard.
11. **Followup:** – Give any three followup questions on the idea(represent each with a dash “-” and do not number them).
12.**Comparative analysis**-Compare this idea with at least one successful and one failed startup tackling a similar space. Summarize key lessons.
13.**Executive Summary**-Conclude with a short executive summary and your recommendation.
14.**Idea name in short**-Must be aptable(donot hightlight this like "" or anyways)


Also:
- Keep the tone professional, analytical, and actionable.
- Format your response in clear Markdown with numbered sections.
- Limit the analysis to approximately {selected_words} words for clarity in the content.
- maintain the report output must be in the particular format always for any idea 
- donot use numbers like 1,2etc for subheading in each of the section instead represent like '-'(**important**)
- Give the output according to serial number

**Business Idea:**
{idea}
"""
        }
    ]
)

                raw_response = completion.choices[0].message.content
                print(raw_response)
                format_response=format_analysis(raw_response)
                split_response=split_sections(format_response)
                for split in split_response:
                    if split['section_number']==11:
                        follow_up_q=split["content"]
                        split_response.remove(split)
                    if split['section_number']==14:
                        session["idea"]=split["content"]
                        split_response.remove(split)
                session["splitted_content"]=split_response
                session["questions"] = [line.strip("- ").strip() for line in follow_up_q.strip().splitlines() if line.strip()]
                

                flash(f"Review your report in the carousel above", "success")
                return redirect(url_for('followup'))
    return render_template('ai.html', form=text_box_form, show_notfollowup=True, year=current_year)

@app.route("/followup", methods=['POST', 'GET'])
def followup():
    followup_form = FollowUpForm()
    answer_text=""
    if request.method == "POST":
        action = request.form.get("action")
        if action == "download":
            return redirect(url_for("download_report"))
        elif action == "another_validator":
            return redirect(url_for("wolfieai"))

    followup_form.answer_text.data = answer_text
    report_list=session["splitted_content"]
    questions_list=session["questions"]
    zipped_reports = list(zip(report_list, range(1, 13)))
    q_list=list(zip(questions_list,range(0,3)))
    return render_template("ai.html", followup_form=followup_form, show_notfollowup=False, year=current_year,report_pairs=zipped_reports,q_lists=q_list)

@app.route("/followup-answer", methods=["POST"])
def followup_answer():
    selected_action = request.json.get("action")
    if not FollowUp.query.filter_by(followQuestion=selected_action).first():
                completion=client.chat.completions.create(model="gpt-4o",messages=[
                    {"role":"system",
                     "content":("You are a expert in answering questions related to startups and business sector guiding young minds")
                    },
                    {"role":"user"
                     ,"content":f"Give the short, simple but detailed answer for this question {selected_action} which is related to {session["idea"]} in less 30 words"}])
                answer_text = completion.choices[0].message.content.strip()
                new_followup = FollowUp(followQuestion=f"{session["idea"]},{selected_action}", answer=answer_text)
                db.session.add(new_followup)
                db.session.commit()
    else:
        answer_text=FollowUp.query.filter_by(followQuestion=f"{session["idea"]},{selected_action}").first().answer
    
    return jsonify({"answer": answer_text})


@app.route("/download")
@requires_any_plan("Pro", "Elite")
def download_report():
    if current_user.subscription_plan not in ["Pro", "Elite"]:
        flash("Please upgrade to download reports.", "warning")
        return redirect(url_for("followup"))

    now = datetime.utcnow()
    delta = now - current_user.subscription_date

    if delta.days >= 30:
        current_user.downloads_count = 0
        current_user.subscription_plan = "Free"
        db.session.commit()
        flash("Your subscription expired. Please subscribe again.", "warning")
        return redirect(url_for('subscribe'))

    if current_user.subscription_plan == "Pro":
        if current_user.downloads_count >= 10:
            flash("You have reached your 10 downloads limit. Upgrade to Elite for unlimited downloads.", "warning")
            return redirect(url_for("followup"))

    current_user.downloads_count = (current_user.downloads_count or 0) + 1
    db.session.commit()

    flash("Download successful.", "success")

    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)

    # Register Audiowide font
    pdfmetrics.registerFont(TTFont("Audiowide", "Audiowide-Regular.ttf"))

    # Colors and fonts
    COLORS = {
        "dark_bg": HexColor("#0F172A"),
        "primary": HexColor("#38BDF8"),
        "accent": HexColor("#1E40AF"),
        "text_light": HexColor("#F1F5F9"),
        "section_title": HexColor("#60A5FA"),  # Added for section titles
    }
    FONTS = {
        "brand": ("Audiowide", 24),
        "heading": ("Helvetica-Bold", 18),
        "section_title": ("Helvetica-Bold", 14),  # Added for section titles
        "body": ("Helvetica", 12),
        "footer": ("Helvetica-Oblique", 10),
    }

    # Page sizes and layout
    PAGE_WIDTH, PAGE_HEIGHT = A4
    LEFT_MARGIN = 70
    RIGHT_MARGIN = PAGE_WIDTH - 70
    TOP_MARGIN = PAGE_HEIGHT - 70
    BOTTOM_MARGIN = 50
    CONTENT_WIDTH = RIGHT_MARGIN - LEFT_MARGIN

    def fill_background():
        """Fill the dark background on the page."""
        p.setFillColor(COLORS["dark_bg"])
        p.rect(0, 0, PAGE_WIDTH, PAGE_HEIGHT, fill=1)

    def draw_footer(page_number):
        """Draw footer with page number."""
        p.setFont(*FONTS["footer"])
        p.setFillColor(COLORS["accent"])
        footer_text = f"Page {page_number}"
        p.drawRightString(PAGE_WIDTH - 50, 30, footer_text)
        p.drawString(50, 30, "Generated by Wolfie AI Validator")

    def combine_sections_for_pdf(sections):
        """Combine sections with highlighted titles for PDF generation."""
        if not sections:
            return "No sections to display."
        
        combined_parts = []
        for section in sections:
            section_header = section['section']
            section_content = section['content'].strip()
            
            if section_header and len(section_header) >= 3:
                if section_header[0:2] in ["10", "12", "13"]:
                    clean_header = section_header[3:].strip()
                else:
                    clean_header = section_header[2:].strip()
            else:
                clean_header = section_header
            
            combined_parts.append({
                'title': clean_header,
                'content': section_content
            })
        
        return combined_parts

    fill_background()
    current_page = 1

    p.setFont(*FONTS["brand"])
    p.setFillColor(COLORS["primary"])
    brand_text = "Wolfie"
    p.drawRightString(PAGE_WIDTH - 70, TOP_MARGIN + 20, brand_text)


    # Main heading
    idea_heading = session.get("idea", "Your AI-Generated Report")
    wrapped_heading = simpleSplit(
        idea_heading,
        FONTS["heading"][0],
        FONTS["heading"][1],
        CONTENT_WIDTH
    )

    y_pos = TOP_MARGIN - 10
    p.setFont(*FONTS["heading"])
    p.setFillColor(COLORS["primary"])

    for line in wrapped_heading:
        p.drawString(LEFT_MARGIN, y_pos, line)
        y_pos -= 24
    p.setStrokeColor(COLORS["accent"])
    p.setLineWidth(2)
    p.line(LEFT_MARGIN, y_pos, RIGHT_MARGIN, y_pos)
    y_pos -= 30

    splitted_content = session.get("splitted_content", [])
    combined_sections = combine_sections_for_pdf(splitted_content)

  
    text = p.beginText(LEFT_MARGIN, y_pos)
    text.setFont(*FONTS["body"])
    text.setFillColor(COLORS["text_light"])

    line_height = 18
    section_title_height = 22
    max_y = BOTTOM_MARGIN + 40

    for section in combined_sections:
        if text.getY() <= max_y + section_title_height + 10:
            p.drawText(text)
            draw_footer(current_page)
            p.showPage()
            current_page += 1
            fill_background()

            text = p.beginText(LEFT_MARGIN, TOP_MARGIN)
            text.setFont(*FONTS["body"])
            text.setFillColor(COLORS["text_light"])

        p.drawText(text)  
        
        title_y = text.getY() - 5
        p.setFillColor(COLORS["accent"])
        p.rect(LEFT_MARGIN - 5, title_y - 15, CONTENT_WIDTH + 10, 20, fill=1)
        
        p.setFont(*FONTS["section_title"])
        p.setFillColor(COLORS["text_light"])
        p.drawString(LEFT_MARGIN, title_y - 10, section['title'])
        
        text = p.beginText(LEFT_MARGIN, title_y - 35)
        text.setFont(*FONTS["body"])
        text.setFillColor(COLORS["text_light"])

        content_lines = []
        for raw_line in section['content'].splitlines():
            wrapped = simpleSplit(
                raw_line,
                FONTS["body"][0],
                FONTS["body"][1],
                CONTENT_WIDTH
            )
            content_lines.extend(wrapped if wrapped else [""])

        for line in content_lines:
            if text.getY() <= max_y:
                # Page break
                p.drawText(text)
                draw_footer(current_page)
                p.showPage()
                current_page += 1
                fill_background()

                # Reset text position
                text = p.beginText(LEFT_MARGIN, TOP_MARGIN)
                text.setFont(*FONTS["body"])
                text.setFillColor(COLORS["text_light"])

            text.textLine(line)

        # Add spacing between sections
        text.textLine("")
        text.textLine("")

    # Closing message
    text.textLine("")
    text.textLine("Thank you for using Wolfie AI Validator.")
    text.setFillColor(COLORS["accent"])
    text.textLine("This report was generated dynamically as a PDF.")

    p.drawText(text)
    draw_footer(current_page)

    p.showPage()
    p.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="report.pdf",
        mimetype="application/pdf"
    )

@app.route("/newsblog")
def newsblog():
    all_blogs = db.session.execute(
        db.select(Blog).order_by(Blog.timestamp.desc()).where((Blog.year == current_year) &(Blog.month == current_month) &(Blog.date == current_date))).scalars().all()
    return render_template('newsblog.html', blogs=all_blogs, logged_in=current_user.is_authenticated, year=datetime.now().year)

@app.route("/readmore/<int:id>")
def readmore(id):
    readblog = db.session.execute(db.select(Blog).where(Blog.id == id)).scalar()
    return render_template("readmore.html", blog=readblog, year=datetime.now().year)

@app.route('/forgot', methods=['POST', 'GET'])
def forgot():
    email_form = EmailForm()
    if email_form.validate_on_submit():
        if db.session.execute(db.select(User).where(User.email == email_form.email.data)).scalar():
            if db.session.execute(db.select(User).where(User.auth_provider=="Local")).scalar():
                otp = str(random.randint(10000, 99999))
                session['reset_email'] = email_form.email.data
                session['otp'] = otp
                otp_code=render_template('otp.html',otp=otp,year=current_year)
                message = Mail(
                from_email='varalaxminarsimha@gmail.com',
                to_emails=email_form.email.data,
                subject='OTP CODE',
                html_content=otp_code)
                try:
                    sg = SendGridAPIClient(os.environ.get("SENDGRID_API_KEY"))
                    response = sg.send(message)
                    print(f"Email sent! Status Code: {response.status_code}")
                except Exception as e:
                    print(e)
                    print('Not sent')
                flash(f"Check your email for OTP {session['otp']}", "success")
                return redirect(url_for('otp'))
            else:
                flash("This email is authenticated through google","danger")
                return redirect(url_for('signin_page'))
        else:
            flash("This email is not registered. Please sign up first.", "danger")
            return redirect(url_for('signup_page'))
    return render_template("forgot.html", email_form=email_form, otp_form=None,reset_form=None,step=None)

@app.route('/otp', methods=['POST', 'GET'])
def otp():
    otp_form = Otp()
    if otp_form.validate_on_submit():
        if otp_form.otp.data == session.get('otp'):
            flash("OTP verified.", "success")
            return redirect(url_for('reset_password'))
        else:
            flash("Invalid OTP", "danger")
            return redirect(url_for('otp'))
    return render_template("forgot.html", email_form=None, otp_form=otp_form,reset_form=None, step="otp")

@app.route("/reset",methods=['POST','GET'])
def reset_password():
    reset_form=ForgotPassword()
    if reset_form.validate_on_submit():
          new_password=reset_form.new_password.data
          email=session.get("reset_email")
          hashed_password = generate_password_hash(new_password, method="pbkdf2:sha256", salt_length=8)
          user = db.session.execute(db.select(User).where(User.email == email)).scalar()
          if user:
              user.password=hashed_password
              db.session.commit()
              return redirect(url_for('signin_page'))
    return render_template("forgot.html",email_form=None,otp_form=None,reset_form=reset_form,step="reset")


@app.route('/signout')
@login_required
def signout_page():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for('home_page'))

@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404

def send_daily_blog_email():
 with app.app_context():
        users = db.session.execute(db.select(User)).scalars().all()
        for user in users:
           if user.subscription_plan in ["Elite","Pro","Starter"]:
                if user.subscription_plan=="Elite":
                    all_blogs = db.session.execute(db.select(Blog).order_by(Blog.timestamp.desc()).where((Blog.year == current_year) &(Blog.month == current_month) &(Blog.date == current_date))).scalars().all()
                elif user.subscription_plan=="Pro":
                    all_blogs = db.session.execute(db.select(Blog).order_by(Blog.timestamp.desc()).where((Blog.year == current_year) &(Blog.month == current_month) &(Blog.date == current_date) & Blog.genre.in_(["startup", "Technology","ai","software","startups"]))).scalars().all()
                elif user.subscription_plan=="Starter":
                    all_blogs = db.session.execute(db.select(Blog).order_by(Blog.timestamp.desc()).where((Blog.year == current_year) &(Blog.month == current_month) &(Blog.date == current_date) & Blog.genre.in_(["startup","startups"]))).scalars().all()
                blog_content=render_template("email.html",blogs=all_blogs,date=formatted_date)
                message = Mail(
                    from_email='varalaxminarsimha@gmail.com',
                    to_emails=user.email,
                    subject='NewsBlogs Today',
                    html_content=blog_content
                )

                try:
                    sg = SendGridAPIClient(os.environ.get("SENDGRID_API_KEY"))
                    response = sg.send(message)
                    print(f"Email sent! Status Code: {response.status_code}")
                except Exception as e:
                    print('Not sent')


if __name__ == "__main__":
    scheduler = BackgroundScheduler()
    scheduler.add_job(func=send_daily_blog_email,trigger="cron",hour=7,minute=0)
    scheduler.add_job(func=fetch_and_store_blogs,trigger="interval",hours=6)
    scheduler.start()
    print("Scheduler started. Flask app running...")
    app.run(debug=True)
