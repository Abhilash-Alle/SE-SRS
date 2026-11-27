# NutriPlan AI — AI-Based Diet and Meal Planning System

NutriPlan AI is a full-stack nutrition and meal planning web application built with **HTML5, CSS3, Vanilla JavaScript, Chart.js, Python Flask, SQLite, Pandas, and NumPy**.

## Project Structure

```text
AI_Diet_Meal_Planning_System/
├── requirements.txt
├── README.md
├── frontend/
│   ├── index.html                  # Existing landing homepage (preserved)
│   ├── css/
│   │   ├── style.css               # Homepage stylesheet
│   │   └── app.css                 # Application pages stylesheet
│   ├── js/
│   │   ├── script.js               # Homepage interactions + auth navbar sync
│   │   └── app.js                  # Chart.js visualizations + Admin modal
│   └── assets/images/              # Food photography assets
└── backend/
    ├── app.py                      # Main Flask application and routes
    ├── config.py                   # App paths and configuration
    ├── database.py                 # SQLite schema initialization and CSV seed loader
    ├── auth.py                     # Password hashing, validation, session & role guards
    ├── nutrition.py                # Educational BMI, BMR (Mifflin-St Jeor), TDEE calculations
    ├── recommender.py              # Pandas/NumPy preference filtering, scoring & meal swap
    ├── data/food_dataset.csv       # Sample 32-item food dataset
    ├── instance/nutriplan.db       # Auto-generated SQLite database
    ├── templates/                  # Jinja2 HTML templates (login, register, profile, meal_plan, dashboard, admin)
    └── tests/test_app.py           # Automated test suite
```

## Setup & Run Instructions (Windows)

1. Open PowerShell inside `AI_Diet_Meal_Planning_System`:
   ```powershell
   cd c:\Users\chand\Downloads\SE_SRS\AI_Diet_Meal_Planning_System
   ```

2. (Optional) Create and activate a virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install Python dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

4. Run the automated test suite:
   ```powershell
   python -m unittest discover -s backend/tests -v
   ```

5. Start the Flask web server:
   ```powershell
   python -m backend.app
   ```

6. Open your browser to:
   - Homepage: `http://127.0.0.1:5000/`
   - Login: `http://127.0.0.1:5000/login`
   - Register: `http://127.0.0.1:5000/register`

## Default Demo Admin Credentials

- **Email:** `admin@nutriplan.ai`
- **Password:** `Admin@123`

> **Educational Note:** BMI, BMR, TDEE, daily calorie estimates, and sample meal nutrition values are provided for academic demonstration purposes only and do not constitute medical or clinical advice.
