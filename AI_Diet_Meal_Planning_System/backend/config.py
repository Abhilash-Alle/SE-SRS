"""Configuration settings for the NutriPlan AI Flask application."""

import os


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
DATA_DIR = os.path.join(BASE_DIR, "data")


class Config:
    """Default Flask configuration suitable for local academic demonstration."""

    FRONTEND_DIR = FRONTEND_DIR
    SECRET_KEY = os.environ.get("NUTRIPLAN_SECRET_KEY", "nutriplan-ai-local-dev-key-2026")
    DATABASE_PATH = os.environ.get(
        "NUTRIPLAN_DB_PATH", os.path.join(INSTANCE_DIR, "nutriplan.db")
    )
    FOOD_DATASET_PATH = os.path.join(DATA_DIR, "food_dataset.csv")
    ADMIN_EMAIL = os.environ.get("NUTRIPLAN_ADMIN_EMAIL", "admin@nutriplan.ai")
    ADMIN_PASSWORD = os.environ.get("NUTRIPLAN_ADMIN_PASSWORD", "Admin@123")
