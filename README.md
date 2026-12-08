# QuizGenius — AI-Powered Online Quiz

**Live demo: [quizgenius-sandy.vercel.app](https://quizgenius-sandy.vercel.app)**

Create a free account on the live site to generate and take quizzes.

## About the project

QuizGenius is an interactive Flask web application for generating, taking, and reviewing AI-powered quiz questions. Users can register, log in, generate quizzes on any topic with a chosen difficulty, take the quiz, and view their results along with a history of past attempts on their personal dashboard.

### Key features

- **AI-generated quizzes**: Generate 5, 10 or 15 questions on any topic and difficulty using the Gemini API.
- **Guided quiz flow**: A sticky question navigator shows which questions are answered and jumps to any of them; unanswered questions are highlighted before submit.
- **Answer review**: Filter the review to incorrect or correct answers, and retry the same topic in one click.
- **Progress dashboard**: Recent-score trend chart, per-topic average scores (weakest topic called out), time taken per attempt and one-click retry.
- **User authentication**: Register and log in with hashed passwords, a show/hide password toggle, a password-strength meter, a Caps Lock warning and an optional "Keep me signed in". After logging in you return to the page you originally asked for.
- **Quiz history**: View past attempts, scores, and durations on your personal dashboard.
- **Responsive UI**: Works on desktop and mobile devices.
- **Containerized**: Runs locally via Python or as a Docker image.
- **Cloud deployed**: Hosted on Vercel with a Neon PostgreSQL database; uses SQLite automatically when no database URL is configured.
- **Resilient AI calls**: Retries automatically when Gemini is temporarily overloaded and shows a clear message if it stays busy.
- **CI/CD ready**: Jenkins pipeline with unit/integration tests, SonarQube static analysis, Trivy security scanning, and Docker deployment.

## How to start and load the project

### Option 1 — Run locally with Python

1. **Clone the repository**

   ```bash
   git clone https://github.com/AkshatKunder/DevOps_LabCA.git
   cd DevOps_LabCA
   ```

2. **Create and activate a virtual environment**

   ```bash
   python -m venv .venv
   # Windows
   .venv\Scripts\activate
   # macOS / Linux
   source .venv/bin/activate
   ```

3. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**

   Copy the example file and fill in your values:

   ```bash
   copy .env.example .env        # Windows
   cp .env.example .env          # macOS / Linux
   ```

   Edit `.env` and set:
   - `GEMINI_API_KEY` — your Gemini API key (get one at https://aistudio.google.com/apikey)
   - `FLASK_SECRET_KEY` — a random secret for Flask sessions (change in production)
   - `DATABASE_URL` *(optional)* — a PostgreSQL connection string. When set, the app uses PostgreSQL instead of SQLite (this is how the Vercel deployment runs).
   - `QUIZ_DB_PATH` *(optional)* — where to keep the SQLite database; defaults to `quiz_app.db` in the project root. Point it at a mounted volume in Docker so history survives redeploys.

5. **Start the application**

   ```bash
   python run.py
   ```

6. **Open the app**

   Visit `http://localhost:5000` in your browser. Register a new account, then log in to generate and take quizzes.

### Option 2 — Run with Docker

1. **Build the image**

   ```bash
   docker build -t quizgenius:latest .
   ```

2. **Run the container**

   ```bash
   docker run -d --name quizgenius -p 5000:5000 -e GEMINI_API_KEY=your-key -e FLASK_SECRET_KEY=your-secret quizgenius:latest
   ```

3. **Open the app**

   Visit `http://localhost:5000`.

### Option 3 — Deploy to Vercel

The live site runs on [Vercel](https://vercel.com). Vercel detects the Flask app automatically through `api/index.py`, so no `vercel.json` is needed.

1. **Install the CLI and log in**

   ```bash
   npm i -g vercel
   vercel login
   ```

2. **Link the project** (run in the project folder)

   ```bash
   vercel link
   ```

3. **Add a database.** Vercel's filesystem is not persistent, so the app needs PostgreSQL there. In the Vercel dashboard open the project → **Storage** → **Create Database** → **Neon** (free tier) and connect it to Production and Preview. This sets `DATABASE_URL` automatically; tables are created on first start.

4. **Add the secrets** for both Production and Preview:

   ```bash
   vercel env add GEMINI_API_KEY
   vercel env add FLASK_SECRET_KEY
   ```

5. **Deploy**

   ```bash
   vercel            # preview deployment
   vercel --prod     # production deployment
   ```

On Vercel the app trusts the platform's proxy headers and marks session and remember-me cookies as HTTPS-only. `.vercelignore` keeps `.env` files, the local database and CI-only files out of the upload.

## Project structure

```
app/              # Python application code
├── __init__.py   # Flask app factory and extensions
├── ai.py         # AI quiz generation (Gemini)
├── auth.py       # Authentication blueprint (login/register)
├── database.py   # Database layer: SQLite locally, PostgreSQL when DATABASE_URL is set
├── quiz.py       # Quiz constants and input validation (difficulties, question counts)
└── routes.py     # URL routes (home, generate, result, dashboard)

templates/        # HTML templates
├── base.html     # Base layout
├── index.html    # Quiz generation form
├── quiz.html     # Quiz page
├── result.html   # Quiz result page
├── dashboard.html # Quiz history dashboard
├── login.html    # Login page
├── register.html # Registration page
└── _auth_macros.html # Shared login/register pieces (side panel, flashes, password field)

api/
└── index.py      # Vercel entry point (exposes the Flask app)

static/           # Static assets
├── css/style.css # Styles
└── js/script.js  # Client-side script

tests/            # Test suite
├── test_app.py           # Unit tests
└── test_integration.py   # Integration tests

quality/          # Quality gate helper scripts
docs/             # Project documentation

.dockerignore     # Docker ignore rules
.vercelignore     # Files never uploaded to Vercel (secrets, local DB, CI files)
.python-version   # Python version used by Vercel (3.12)
Dockerfile        # Docker image definition
Jenkinsfile       # CI/CD pipeline
run.py            # Application entry point
requirements.txt  # Python dependencies
sonar-project.properties  # SonarQube configuration
```

## Tech stack

- **Flask** — Web framework
- **Flask-Login** — User session management
- **SQLite** — Local and Docker database
- **PostgreSQL (Neon)** — Production database on Vercel, via psycopg
- **Gemini API** — AI quiz question generation
- **HTML5/CSS3/JavaScript** — Frontend
- **pytest** — Unit and integration testing
- **Docker** — Containerization
- **Jenkins** — CI/CD pipeline
- **SonarQube** — Static code analysis
- **Trivy** — Container security scanning
- **Vercel** — Cloud hosting for the live demo

## CI/CD pipeline

The `Jenkinsfile` defines the following stages:

1. **Build** — Install Python dependencies
2. **Unit Tests** — Run `tests/test_app.py`
3. **Integration Tests** — Run `tests/test_integration.py`
4. **SonarQube Analysis** — Static analysis with the Sonar Scanner
5. **SonarQube Quality Gate** — Fail the build if the quality gate is not OK
6. **Docker Build** — Build the application image
7. **Trivy Security Scan** — Vulnerability scan on the Docker image
8. **Deploy** — Run the container on port 5000

## Deployment

| Where | How | Database |
|-------|-----|----------|
| **Live demo** | [quizgenius-sandy.vercel.app](https://quizgenius-sandy.vercel.app) on Vercel | Neon PostgreSQL |
| **Local** | `python run.py` → http://localhost:5000 | SQLite (`quiz_app.db`) |
| **Docker / Jenkins** | `Deploy` stage runs the image on port 5000 | SQLite inside the container |

The Vercel project is connected to this GitHub repository: pushing a branch creates a preview deployment, and pushing to `main` updates production.

## License

MIT