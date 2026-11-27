"""SQLite database initialization, connection management, and seed data."""

import csv
import os
import sqlite3
from werkzeug.security import generate_password_hash
from backend.config import Config


def get_db_connection(db_path=None):
    """Open a SQLite connection configured with dict-like rows and foreign keys."""
    target_path = db_path or Config.DATABASE_PATH
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    conn = sqlite3.connect(target_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path=None, dataset_path=None):
    """Create all required tables and seed initial food items and default accounts."""
    conn = get_db_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS user_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                age INTEGER NOT NULL,
                gender TEXT NOT NULL,
                height_cm REAL NOT NULL,
                weight_kg REAL NOT NULL,
                activity_level TEXT NOT NULL,
                fitness_goal TEXT NOT NULL,
                dietary_preference TEXT NOT NULL,
                allergies TEXT DEFAULT '',
                disliked_foods TEXT DEFAULT '',
                bmi REAL,
                bmr REAL,
                tdee REAL,
                recommended_calories REAL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS food_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                meal_type TEXT NOT NULL CHECK (meal_type IN ('breakfast', 'lunch', 'snack', 'dinner')),
                dietary_type TEXT NOT NULL CHECK (dietary_type IN ('vegetarian', 'vegan', 'eggetarian', 'non-vegetarian')),
                calories REAL NOT NULL,
                protein_g REAL NOT NULL,
                carbs_g REAL NOT NULL,
                fats_g REAL NOT NULL,
                fiber_g REAL NOT NULL DEFAULT 0,
                allergens TEXT DEFAULT 'none',
                ingredients TEXT DEFAULT '',
                goal_tags TEXT DEFAULT '',
                description TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS meal_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                plan_name TEXT NOT NULL,
                plan_type TEXT NOT NULL CHECK (plan_type IN ('daily', 'weekly')),
                total_calories REAL NOT NULL DEFAULT 0,
                total_protein_g REAL NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS meal_plan_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_plan_id INTEGER NOT NULL,
                day_number INTEGER NOT NULL DEFAULT 1,
                meal_slot TEXT NOT NULL CHECK (meal_slot IN ('breakfast', 'lunch', 'snack', 'dinner')),
                food_item_id INTEGER NOT NULL,
                is_replaced INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (meal_plan_id) REFERENCES meal_plans(id) ON DELETE CASCADE,
                FOREIGN KEY (food_item_id) REFERENCES food_items(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                food_item_id INTEGER,
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                comment TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (food_item_id) REFERENCES food_items(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS progress_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                log_date TEXT NOT NULL,
                log_type TEXT NOT NULL CHECK (log_type IN ('meal_log', 'weight_log')),
                food_item_id INTEGER,
                meal_slot TEXT,
                meal_name TEXT,
                calories REAL DEFAULT 0,
                protein_g REAL DEFAULT 0,
                carbs_g REAL DEFAULT 0,
                fats_g REAL DEFAULT 0,
                weight_kg REAL,
                water_glasses INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (food_item_id) REFERENCES food_items(id) ON DELETE SET NULL
            );
            """
        )

        _seed_food_items(conn, dataset_path or Config.FOOD_DATASET_PATH)
        _seed_default_admin(conn)
        conn.commit()
    finally:
        conn.close()


def _seed_food_items(conn, csv_path):
    """Populate food_items from the sample CSV dataset if the table is empty."""
    existing_count = conn.execute("SELECT COUNT(*) FROM food_items").fetchone()[0]
    if existing_count > 0 or not os.path.isfile(csv_path):
        return

    with open(csv_path, mode="r", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        rows = [
            (
                row["name"].strip(),
                row["meal_type"].strip().lower(),
                row["dietary_type"].strip().lower(),
                float(row["calories"]),
                float(row["protein_g"]),
                float(row["carbs_g"]),
                float(row["fats_g"]),
                float(row.get("fiber_g", 0) or 0),
                row.get("allergens", "none").strip().lower(),
                row.get("ingredients", "").strip().lower(),
                row.get("goal_tags", "").strip().lower(),
                row.get("description", "").strip(),
            )
            for row in reader
        ]

    conn.executemany(
        """
        INSERT INTO food_items (
            name, meal_type, dietary_type, calories, protein_g, carbs_g,
            fats_g, fiber_g, allergens, ingredients, goal_tags, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )


def _seed_default_admin(conn):
    """Create a default admin account for local evaluation if none exists."""
    admin_exists = conn.execute(
        "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
    ).fetchone()
    if admin_exists:
        return

    conn.execute(
        """
        INSERT INTO users (full_name, email, password_hash, role)
        VALUES (?, ?, ?, 'admin')
        """,
        (
            "NutriPlan Admin",
            Config.ADMIN_EMAIL.lower(),
            generate_password_hash(Config.ADMIN_PASSWORD),
        ),
    )
