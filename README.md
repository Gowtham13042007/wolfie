# 🐺 Wolfie AI Validator

Wolfie is a Flask web app that validates startup and business ideas using AI. Describe an idea, pick a report length, and Wolfie returns a structured analysis (market demand, competitors, USP, monetization, verdict and more), lets you ask follow-up questions, and exports the report as a styled PDF. It also runs a startup/tech news feed that is fetched, summarized by AI, and emailed to subscribers every morning.

---

## Features

**AI Idea Validator**
- Classifies the input first (GPT-4o) to make sure it is actually a business or startup idea.
- Generates a report across 11+ categories: Market Demand, Competitive Landscape, USP, Monetization, Feasibility, Growth Potential, Customer Personas, Early Validation, Key Metrics, Final Verdict, Comparative Analysis and Executive Summary.
- Report length of 300, 500 or 700 words, depending on subscription plan.
- Three AI-suggested follow-up questions per idea, answered on demand (and cached in the database).
- Reports are shown as a carousel and can be downloaded as a dark-themed PDF (ReportLab).

**News Blog**
- Every 6 hours, pulls articles from the GNews API for a list of genres (startup, technology, AI, software, business, innovation, finance, world, sustainability).
- Scrapes the full article with `newspaper3k` and summarizes it with GPT-3.5 Turbo.
- Daily digest email sent at 07:00 to paid subscribers via SendGrid, filtered by plan.

**Accounts and Auth**
- Email + password sign-up with a 5-digit OTP sent by email.
- Google OAuth 2.0 sign-in.
- Forgot-password flow with OTP verification.
- Passwords hashed with PBKDF2-SHA256.

**Subscription Plans**

| Plan | Report lengths | PDF download | Daily digest genres |
|---|---|---|---|
| Free | 300 / 500 / 700 words, 1 report per month | No | None |
| Starter | 300 words | No | Startups |
| Pro | 300 / 500 words | Up to 10 per 30 days | Startups, Technology, AI, Software |
| Elite | All lengths | Unlimited | All genres |

Paid plans expire after 30 days (checked at download time).

---

## Screenshots

### Home
Landing page with the "Validate Smarter. Build Braver." hero, a Get Started button and a features section.

![Home page](screenshots/Home.png)

### AI Validation Report
The report is displayed as a swipeable carousel, one section per slide, with progress indicators at the bottom.

| Competitive Landscape | Unique Selling Proposition |
|---|---|
| ![Competitive Landscape slide](screenshots/Slide%281%29.png) | ![USP slide](screenshots/Slide%282%29.png) |

### Follow-up Questions
Pick one of the three AI-suggested questions to get a short answer, then download the report as a PDF or validate another idea.

![Follow-up questions](screenshots/Follow%20Up.png)

### News Blog
Daily startup and tech news, with a short summary card for each article and a Read More button.

![News blog](screenshots/News.png)

### Article Summary
AI-generated summary of the full article, with an audio button and a Back to Page link.

![Article summary](screenshots/Blog.png)

---

## Tech Stack

- **Backend:** Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF
- **Database:** PostgreSQL
- **AI:** OpenAI API (GPT-4o for validation, GPT-3.5 Turbo for article summaries)
- **Email:** SendGrid
- **Scheduling:** APScheduler
- **PDF:** ReportLab
- **News:** GNews API + newspaper3k
- **Auth:** Werkzeug password hashing, Google OAuth (`google-auth-oauthlib`)

---

## Project Structure

```
.
├── main.py                     # Main application (routes, models, scheduler)
├── forms.py                    # WTForms definitions
├── procfile                    # Process file for deployment
├── static/                     # CSS, JS and images
├── Audiowide-Regular.ttf       # Font used for the PDF brand header
├── screenshots/                # Images used in this README
├── client_secret_*.json        # Google OAuth client secrets (do NOT commit)
├── .env                        # Environment variables (do NOT commit)
├── requirements.txt
└── templates/
    ├── home_page.html
    ├── signin.html
    ├── signup.html
    ├── forgot.html
    ├── otp.html                # OTP email template
    ├── email.html              # Daily digest email template
    ├── ai.html                 # Validator + report carousel
    ├── feedback.html
    ├── subscription.html
    ├── newsblog.html
    ├── readmore.html
    └── 404.html
```

---

## Getting Started

### Prerequisites

- **Python 3.12+** (the code uses nested same-type quotes inside f-strings, which require 3.12)
- A running **PostgreSQL** database
- API keys for **OpenAI**, **GNews** and **SendGrid**
- A **Google Cloud OAuth 2.0 client** (Web application)

### 1. Clone and install

```bash
git clone <your-repo-url>
cd <your-repo>
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Suggested `requirements.txt`:

```
Flask
Flask-SQLAlchemy
Flask-Login
Flask-WTF
WTForms
email-validator
psycopg2-binary
python-dotenv
requests
openai
sendgrid
APScheduler
google-auth-oauthlib
reportlab
newspaper3k
lxml_html_clean
```

### 2. Configure environment variables

Create a `.env` file in the project root:

```env
SECRET_KEY=your-long-random-secret
POSTGRESQL=postgresql://user:password@localhost:5432/wolfie
OPENAI_KEY=sk-...
GNEWS_API=your-gnews-token
SENDGRID_API_KEY=SG....
GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
```

### 3. Set up Google OAuth

1. In the [Google Cloud Console](https://console.cloud.google.com/), create an OAuth 2.0 Client ID (type: Web application).
2. Add `http://127.0.0.1:5000/callback` as an authorized redirect URI.
3. Download the client secrets JSON into the project root and update the `client_secrets_file` filename in `main.py` to match.

### 4. Set up SendGrid

Verify your sender address in SendGrid and update the `from_email` used in `main.py` (currently hard-coded in the OTP and digest emails).

### 5. Run

```bash
python main.py
```

Tables are created automatically on startup (`db.create_all()`). The app runs at **http://127.0.0.1:5000**, and the scheduler starts alongside it.

---

## Routes

| Route | Methods | Description |
|---|---|---|
| `/` | GET | Home page |
| `/signin` | GET, POST | Email/password sign-in |
| `/login/google`, `/callback` | GET | Google OAuth flow |
| `/signup` | GET, POST | Sign-up with OTP (send / verify steps) |
| `/forgot`, `/otp`, `/reset` | GET, POST | Password reset flow |
| `/signout` | GET | Log out |
| `/wolfieai` | GET, POST | Submit an idea for validation |
| `/followup` | GET, POST | View report, follow-up questions, download |
| `/followup-answer` | POST (JSON) | AI answer for a follow-up question |
| `/download` | GET | Download report PDF (Pro / Elite) |
| `/subscribe` | GET, POST | Choose a subscription plan |
| `/newsblog` | GET | Today's news articles |
| `/readmore/<id>` | GET | Full summarized article |
| `/feedback` | GET, POST | Submit feedback and rating |

---

## Database Models

- **User**: profile, hashed password, plan, subscription date, download count, free-usage date, auth provider (`Local` / `Google`)
- **Blog**: news article with genre, summary, image, URL and date fields
- **Idea**: submitted idea and requested word count
- **FollowUp**: cached follow-up question and answer
- **FeedBackReview**: name, email, rating and feedback text

---

## Scheduled Jobs

| Job | Schedule | Purpose |
|---|---|---|
| `fetch_and_store_blogs` | Every 6 hours | Fetch, scrape and summarize news |
| `send_daily_blog_email` | Daily at 07:00 | Email the digest to paid users |

---

## Known Issues / Before Deploying to Production

- **Secrets:** never commit `.env` or the Google client secrets JSON. Rotate them if they were ever pushed.
- **`OAUTHLIB_INSECURE_TRANSPORT = "1"`** and `debug=True` are for local development only. Remove them and serve over HTTPS in production.
- **Payments:** `/subscribe` currently upgrades plans without payment. Integrate a payment provider (e.g. Stripe or Razorpay) and require login on that route.
- **`genre_list`:** `"startup", "startups" "Technology"` is missing a comma, so Python joins them into `"startupsTechnology"`. Add the comma.
- **Date globals:** `current_date`, `current_month` and `current_year` are computed once at startup, so a long-running server will show stale "today" values. Compute them per request/job instead.
- **Signup session:** the raw password is stored in the session during OTP verification. Prefer hashing it before storing.
- **Google callback:** existing users who sign in with Google are currently shown an error. Consider logging them in when `auth_provider == "Google"`.
- **Scheduler with `debug=True`:** the reloader can start the scheduler twice. Use `use_reloader=False` or run via a production server with a single scheduler process.

---

## Roadmap Ideas

- Real payment integration and automatic plan expiry
- Per-user report history
- Export to DOCX
- Admin dashboard for feedback and news management

---

## License

Add your license here (e.g. MIT).

## Author

Built by **Wolfie AI** team. Feedback is welcome through the in-app feedback form.
