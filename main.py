import pathlib
from flask import Flask, render_template, redirect, url_for, request, flash, send_file, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import Integer, String, DateTime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin, login_user, LoginManager, login_required, current_user, logout_user
import requests
from datetime import datetime
from wolfie.forms import *
import io
from reportlab.pdfgen import canvas
import time
import random
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from apscheduler.schedulers.background import BackgroundScheduler
from functools import wraps
from google_auth_oauthlib.flow import Flow
import os
from dotenv import load_dotenv

load_dotenv()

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

# Initialize Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")  # Secret key for forms

GOOGLE_CLIENT_ID=os.environ.get("GOOGLE_CLIENT_ID")
client_secrets_file=os.path.join(pathlib.Path(__file__).parent,"client_secret_762313127474-7hfsu2iacq6iacq5j0dm2pgc8k49s1ab.apps.googleusercontent.com.json")
os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
flow=Flow.from_client_secrets_file(client_secrets_file=client_secrets_file,scopes=["https://www.googleapis.com/auth/userinfo.profile","https://www.googleapis.com/auth/userinfo.email","openid"],redirect_uri="http://127.0.0.1:5000/callback")

class BlogBase(DeclarativeBase): pass
class UserBase(DeclarativeBase): pass
class FeedbackBase(DeclarativeBase): pass

# Database configuration
# Use PostgreSQL for all databases
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get("POSTGRESQL")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


# Initialize DB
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
    title: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String, nullable=False)
    content:Mapped[str]=mapped_column(String,nullable=True)
    image: Mapped[str] = mapped_column(String, nullable=True)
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

# ---------- DB Initialization ----------
with app.app_context():
       db.create_all()

def fetch_and_store_blogs():
 with app.app_context():
       for genre in genre_list:
            api_key = os.environ.get("GNEWS_API")
            g_news_url = "https://gnews.io/api/v4/search"

            params = {
                "q": genre,
                "lang": "en",
                "max": 10,
                "apikey": api_key
            }

            response = requests.get(url=g_news_url, params=params)
            if response.status_code == 200:
                startup_json = response.json()
                for article in startup_json.get("articles", []):
                    title = article.get("title")
                    description = article.get("description")
                    image = article.get("image")

                    if not Blog.query.filter_by(title=title).first():
                        new_blog = Blog(title=title, description=description, image=image,date=current_date,month=current_month,year=current_year,timestamp=datetime.utcnow())
                        db.session.add(new_blog)
                db.session.commit()
            else:
                print("Error fetching articles:", response.status_code, response.text)
            time.sleep(1)

# ---------- Routes ----------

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

    if not session["state"] == request.args["state"]:
        flash("State mismatch. Please try again.", "danger")
        return redirect(url_for("signin_page"))

    credentials = flow.credentials
    userinfo_response = requests.get("https://www.googleapis.com/oauth2/v1/userinfo",params={"alt": "json"},headers={"Authorization": f"Bearer {credentials.token}"})

    if userinfo_response.status_code != 200:
        flash("Failed to fetch user info.", "danger")
        return redirect(url_for("signin_page"))

    user_info = userinfo_response.json()
    email = user_info["email"]
    first_name = user_info.get("given_name", "Google")
    last_name = user_info.get("family_name", "User")

    user = db.session.execute(db.select(User).where(User.email == email)).scalar()

    if not user:
        random_password = generate_password_hash(os.urandom(12).hex())
        user = User(
            first_name=first_name,
            last_name=last_name,
            email=email,
            password=random_password,
            subscription_plan="Free",
            subscription_date=datetime.utcnow(),
            downloads_count=0
        )
        db.session.add(user)
        db.session.commit()

    login_user(user)
    flash("Logged in with Google 🎉", "success")
    return redirect(url_for("home_page"))


@app.route("/signup", methods=['GET', 'POST'])
def signup_page():
    signup_form = SignUp()
    if signup_form.validate_on_submit():
        if db.session.execute(db.select(User).where(User.email == signup_form.email.data)).scalar():
            flash("You've already signed up with that email, log in instead", "danger")
            return redirect(url_for('signin_page'))
        else:
            hashed_password = generate_password_hash(signup_form.password.data, method="pbkdf2:sha256", salt_length=8)
            add_user = User(
                first_name=signup_form.first_name.data,
                last_name=signup_form.last_name.data,
                email=signup_form.email.data,
                password=hashed_password
            )
            db.session.add(add_user)
            db.session.commit()
            flash("Signup successful 🎉", "success")
            login_user(add_user)
            add_user.subscription_date=datetime.utcnow()
            add_user.downloads_count=0
            db.session.commit()
            return redirect(url_for('home_page'))
    return render_template('signup.html', form=signup_form, logged_in=current_user.is_authenticated)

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
@login_required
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
@login_required
def wolfieai():
    text_box_form = ValidatorForm()
    if text_box_form.validate_on_submit():
        selected_words = text_box_form.reportlength.data
        plan = current_user.subscription_plan

        now = datetime.utcnow()
        can_generate = False

        if plan == "Free":
            if current_user.free_usage_date and current_user.free_usage_date.month == now.month and current_user.free_usage_date.year == now.year:
                flash("You have already used your free generation this month.", "warning")
                return redirect(url_for('home_page'))
            if selected_words in ["300", "500", "800"]:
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
            if plan == "Free":
                current_user.free_usage_date = now
                db.session.commit()

            flash(f"Review your report in the carousel above", "success")
            return redirect(url_for('followup'))
    return render_template('ai.html', form=text_box_form, show_notfollowup=True, year=current_year)

@app.route("/followup", methods=['POST', 'GET'])
def followup():
    followup_form = FollowUpForm()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "download":
            return redirect(url_for("download_report"))
        elif action == "another_validator":
            return redirect(url_for("wolfieai"))
    return render_template("ai.html", followup_form=followup_form, show_notfollowup=False, year=current_year)

@app.route("/download")
@requires_any_plan("Starter", "Pro", "Elite")
def download_report():
    # Check if the user has a valid plan
    if current_user.subscription_plan not in ["Pro", "Elite"]:
        flash("Please upgrade to download reports.", "warning")
        return redirect(url_for("followup"))


    now = datetime.utcnow()
    delta = now - current_user.subscription_date

    # Handle expired subscriptions
    if delta.days >= 30:
        current_user.downloads_count = 0
        current_user.subscription_plan = "Free"
        db.session.commit()
        flash("Your subscription expired. Please subscribe again.", "warning")
        return redirect(url_for('subscribe'))

    # Check Pro plan download limit
    if current_user.subscription_plan == "Pro":
        if current_user.downloads_count >= 10:
            flash("You have reached your 10 downloads limit. Upgrade to Elite for unlimited downloads.", "warning")
            return redirect(url_for("followup"))

    # Increment download count
    current_user.downloads_count = (current_user.downloads_count) + 1
    db.session.commit()

    flash("Download successful.", "success")

    # Generate PDF once
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer)
    p.setFont("Helvetica", 12)
    p.drawString(100, 750, "Your AI-Generated Report")
    p.drawString(100, 730, "-------------------------")
    p.drawString(100, 710, "Thank you for using Wolfie AI Validator.")
    p.drawString(100, 690, "This report was generated dynamically as a PDF.")
    p.showPage()
    p.save()
    buffer.seek(0)
    return send_file(buffer,as_attachment=True,download_name="report.pdf",mimetype="application/pdf")


@app.route("/newsblog")
def newsblog():
    all_blogs = db.session.execute(
        db.select(Blog).order_by(Blog.timestamp.desc()).where((Blog.year == current_year) &(Blog.month == current_month) &(Blog.date == current_date))).scalars().all()
    return render_template('newsblog.html', blogs=all_blogs, logged_in=current_user.is_authenticated, year=datetime.now().year)

@app.route("/readmore/<int:id>")
@login_required
def readmore(id):
    readblog = db.session.execute(db.select(Blog).where(Blog.id == id)).scalar()
    return render_template("readmore.html", blog=readblog, year=datetime.now().year)

@app.route('/forgot', methods=['POST', 'GET'])
def forgot():
    email_form = EmailForm()
    if email_form.validate_on_submit():
        if db.session.execute(db.select(User).where(User.email == email_form.email.data)).scalar():
            otp = str(random.randint(10000, 99999))
            session['reset_email'] = email_form.email.data
            session['otp'] = otp
            otp_code=render_template('otp.html',otp=otp,year=current_year)
            message = Mail(
            from_email='varalaxminarsimha@gmail.com',
            to_emails=email_form.email.data,  # or a list of emails
            subject='OTP CODE',
            html_content=otp_code)
            try:
                sg = SendGridAPIClient(os.environ.get("SENDGRID_API_KEY"))
                response = sg.send(message)
                print(f"Email sent! Status Code: {response.status_code}")
            except Exception as e:
                print(e)
                print('Not sent')
            flash(f"Check your email for OTP", "success")
            return redirect(url_for('otp'))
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
        all_blogs = db.session.execute(db.select(Blog).order_by(Blog.timestamp.desc()).where((Blog.year == current_year) &(Blog.month == current_month) &(Blog.date == current_date))).scalars().all()
        blog_content=render_template("email.html",blogs=all_blogs,date=formatted_date)
        message = Mail(
            from_email='varalaxminarsimha@gmail.com',
            to_emails=['vasu.papani@gmail.com,','papanigowtham@gmail.com'],  # or a list of emails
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
