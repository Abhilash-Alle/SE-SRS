"""Main Flask application for NutriPlan AI."""

from datetime import date
import json
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from backend.auth import (
    admin_required,
    hash_password,
    login_required,
    login_user_session,
    logout_user_session,
    validate_registration_input,
    verify_password,
)
from backend.config import Config
from backend.database import get_db_connection, init_db
from backend.nutrition import (
    ACTIVITY_LABELS,
    DIETARY_OPTIONS,
    EDUCATIONAL_DISCLAIMER,
    GENDER_OPTIONS,
    GOAL_LABELS,
    calculate_nutrition_metrics,
    get_bmi_category,
    validate_profile_inputs,
)
from backend.recommender import (
    MEAL_SLOTS,
    generate_meal_plan,
    get_replacement_options,
)


def create_app(test_config=None):
    """Application factory creating and configuring the NutriPlan AI Flask app."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder=Config.FRONTEND_DIR,
        static_url_path="",
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db_path = app.config["DATABASE_PATH"]
    init_db(db_path=db_path, dataset_path=app.config.get("FOOD_DATASET_PATH"))

    def db():
        return get_db_connection(db_path)

    # ------------------------------------------------------------------
    # Preserved Existing Homepage & Auth Status Endpoint
    # ------------------------------------------------------------------
    @app.route("/")
    def home():
        return send_from_directory(Config.FRONTEND_DIR, "index.html")

    @app.route("/api/auth/me")
    def auth_me():
        if "user_id" not in session:
            return jsonify({"authenticated": False, "user": None})
        return jsonify(
            {
                "authenticated": True,
                "user": {
                    "id": session["user_id"],
                    "full_name": session.get("user_name"),
                    "email": session.get("user_email"),
                    "role": session.get("user_role"),
                },
            }
        )

    # ------------------------------------------------------------------
    # Authentication Routes (Register, Login, Logout)
    # ------------------------------------------------------------------
    @app.route("/register", methods=["GET", "POST"])
    def register():
        if "user_id" in session:
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            errors = validate_registration_input(full_name, email, password, confirm_password)
            if errors:
                for err in errors:
                    flash(err, "error")
                return render_template("register.html", full_name=full_name, email=email), 400

            conn = db()
            try:
                existing = conn.execute(
                    "SELECT id FROM users WHERE email = ?", (email,)
                ).fetchone()
                if existing:
                    flash("An account with this email already exists. Please log in.", "error")
                    return render_template("register.html", full_name=full_name, email=email), 400

                cursor = conn.execute(
                    """
                    INSERT INTO users (full_name, email, password_hash, role)
                    VALUES (?, ?, ?, 'user')
                    """,
                    (full_name, email, hash_password(password)),
                )
                conn.commit()
                user_row = conn.execute(
                    "SELECT * FROM users WHERE id = ?", (cursor.lastrowid,)
                ).fetchone()
            finally:
                conn.close()

            login_user_session(user_row)
            flash("Account created successfully! Complete your profile to get personalized meals.", "success")
            return redirect(url_for("profile"))

        return render_template("register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if "user_id" in session:
            if session.get("user_role") == "admin":
                return redirect(url_for("admin_panel"))
            return redirect(url_for("dashboard"))

        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")

            if not email or not password:
                flash("Please enter both email and password.", "error")
                return render_template("login.html", email=email), 400

            conn = db()
            try:
                user_row = conn.execute(
                    "SELECT * FROM users WHERE email = ?", (email,)
                ).fetchone()
            finally:
                conn.close()

            if not user_row or not verify_password(user_row["password_hash"], password):
                flash("Invalid email or password.", "error")
                return render_template("login.html", email=email), 401

            login_user_session(user_row)
            flash(f"Welcome back, {user_row['full_name']}!", "success")

            next_url = request.args.get("next") or request.form.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            if user_row["role"] == "admin":
                return redirect(url_for("admin_panel"))
            return redirect(url_for("dashboard"))

        return render_template("login.html")

    @app.route("/logout")
    def logout():
        logout_user_session()
        flash("You have been logged out.", "success")
        return redirect(url_for("home"))

    # ------------------------------------------------------------------
    # User Profile & Educational Nutrition Calculations
    # ------------------------------------------------------------------
    @app.route("/profile", methods=["GET", "POST"])
    @login_required
    def profile():
        user_id = session["user_id"]
        conn = db()
        try:
            existing_profile = conn.execute(
                "SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)
            ).fetchone()

            if request.method == "POST":
                selected_allergies = request.form.getlist("allergy_checks")
                custom_allergies = request.form.get("allergies_custom", "")
                combined_allergies = ",".join(
                    part for part in (",".join(selected_allergies), custom_allergies) if part
                )

                payload = {
                    "age": request.form.get("age"),
                    "gender": request.form.get("gender"),
                    "height_cm": request.form.get("height_cm"),
                    "weight_kg": request.form.get("weight_kg"),
                    "activity_level": request.form.get("activity_level"),
                    "fitness_goal": request.form.get("fitness_goal"),
                    "dietary_preference": request.form.get("dietary_preference"),
                    "allergies": combined_allergies,
                    "disliked_foods": request.form.get("disliked_foods", ""),
                }

                cleaned, errors = validate_profile_inputs(payload)
                if errors:
                    for err in errors:
                        flash(err, "error")
                    return render_template(
                        "profile.html",
                        profile=payload,
                        activity_labels=ACTIVITY_LABELS,
                        goal_labels=GOAL_LABELS,
                        dietary_options=DIETARY_OPTIONS,
                        gender_options=GENDER_OPTIONS,
                        disclaimer=EDUCATIONAL_DISCLAIMER,
                    ), 400

                metrics = calculate_nutrition_metrics(
                    age=cleaned["age"],
                    gender=cleaned["gender"],
                    height_cm=cleaned["height_cm"],
                    weight_kg=cleaned["weight_kg"],
                    activity_level=cleaned["activity_level"],
                    fitness_goal=cleaned["fitness_goal"],
                )

                conn.execute(
                    """
                    INSERT INTO user_profiles (
                        user_id, age, gender, height_cm, weight_kg, activity_level,
                        fitness_goal, dietary_preference, allergies, disliked_foods,
                        bmi, bmr, tdee, recommended_calories, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(user_id) DO UPDATE SET
                        age = excluded.age,
                        gender = excluded.gender,
                        height_cm = excluded.height_cm,
                        weight_kg = excluded.weight_kg,
                        activity_level = excluded.activity_level,
                        fitness_goal = excluded.fitness_goal,
                        dietary_preference = excluded.dietary_preference,
                        allergies = excluded.allergies,
                        disliked_foods = excluded.disliked_foods,
                        bmi = excluded.bmi,
                        bmr = excluded.bmr,
                        tdee = excluded.tdee,
                        recommended_calories = excluded.recommended_calories,
                        updated_at = CURRENT_TIMESTAMP
                    """,
                    (
                        user_id,
                        cleaned["age"],
                        cleaned["gender"],
                        cleaned["height_cm"],
                        cleaned["weight_kg"],
                        cleaned["activity_level"],
                        cleaned["fitness_goal"],
                        cleaned["dietary_preference"],
                        cleaned["allergies"],
                        cleaned["disliked_foods"],
                        metrics["bmi"],
                        metrics["bmr"],
                        metrics["tdee"],
                        metrics["recommended_calories"],
                    ),
                )
                conn.commit()
                flash("Profile and nutrition estimates saved to SQLite!", "success")
                return redirect(url_for("profile"))

            profile_dict = dict(existing_profile) if existing_profile else None
            bmi_category = (
                get_bmi_category(profile_dict["bmi"])
                if profile_dict and profile_dict.get("bmi")
                else None
            )
        finally:
            conn.close()

        return render_template(
            "profile.html",
            profile=profile_dict,
            bmi_category=bmi_category,
            activity_labels=ACTIVITY_LABELS,
            goal_labels=GOAL_LABELS,
            dietary_options=DIETARY_OPTIONS,
            gender_options=GENDER_OPTIONS,
            disclaimer=EDUCATIONAL_DISCLAIMER,
        )

    # ------------------------------------------------------------------
    # Meal Recommendation Engine & Saved Meal Plans
    # ------------------------------------------------------------------
    @app.route("/meal-plan", methods=["GET", "POST"])
    @login_required
    def meal_plan():
        user_id = session["user_id"]
        conn = db()
        try:
            user_profile = conn.execute(
                "SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)
            ).fetchone()
            food_rows = conn.execute("SELECT * FROM food_items ORDER BY meal_type, name").fetchall()

            if request.method == "POST":
                if not user_profile:
                    flash("Please complete your profile before generating a meal plan.", "warning")
                    return redirect(url_for("profile"))

                plan_type = request.form.get("plan_type", "daily").lower()
                plan_name = (request.form.get("plan_name") or "").strip()
                if not plan_name:
                    plan_name = (
                        f"Weekly Meal Plan ({date.today().isoformat()})"
                        if plan_type == "weekly"
                        else f"Daily Meal Plan ({date.today().isoformat()})"
                    )

                generated = generate_meal_plan(
                    food_rows=food_rows,
                    profile=dict(user_profile),
                    plan_type=plan_type,
                )

                if generated["compatible_count"] == 0:
                    flash(
                        "No food items match your current dietary, allergy, and dislike filters. Try relaxing a dislike or adding foods in Admin.",
                        "error",
                    )
                    return redirect(url_for("meal_plan"))

                cursor = conn.execute(
                    """
                    INSERT INTO meal_plans (user_id, plan_name, plan_type, total_calories, total_protein_g)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        plan_name,
                        generated["plan_type"],
                        generated["avg_daily_calories"],
                        generated["avg_daily_protein_g"],
                    ),
                )
                new_plan_id = cursor.lastrowid

                plan_items = []
                for day in generated["days"]:
                    for slot in MEAL_SLOTS:
                        meal = day["meals"].get(slot)
                        if meal:
                            plan_items.append((new_plan_id, day["day_number"], slot, int(meal["id"]), 0))

                conn.executemany(
                    """
                    INSERT INTO meal_plan_items (meal_plan_id, day_number, meal_slot, food_item_id, is_replaced)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    plan_items,
                )
                conn.commit()

                if generated["missing_slots"]:
                    flash(
                        f"Saved plan, though no safe food options matched for: {', '.join(generated['missing_slots'])}.",
                        "warning",
                    )
                else:
                    flash("Personalized meal plan generated and saved!", "success")
                return redirect(url_for("meal_plan", plan_id=new_plan_id))

            saved_plans = conn.execute(
                "SELECT * FROM meal_plans WHERE user_id = ? ORDER BY created_at DESC, id DESC",
                (user_id,),
            ).fetchall()

            requested_plan_id = request.args.get("plan_id", type=int)
            active_plan = None
            if saved_plans:
                if requested_plan_id:
                    active_plan = next(
                        (p for p in saved_plans if p["id"] == requested_plan_id),
                        saved_plans[0],
                    )
                else:
                    active_plan = saved_plans[0]

            days_grouped = {}
            if active_plan and user_profile:
                items = conn.execute(
                    """
                    SELECT mpi.id AS item_id, mpi.day_number, mpi.meal_slot, mpi.is_replaced,
                           fi.*
                    FROM meal_plan_items mpi
                    JOIN food_items fi ON mpi.food_item_id = fi.id
                    WHERE mpi.meal_plan_id = ?
                    ORDER BY mpi.day_number ASC,
                             CASE mpi.meal_slot
                               WHEN 'breakfast' THEN 1
                               WHEN 'lunch' THEN 2
                               WHEN 'snack' THEN 3
                               ELSE 4
                             END
                    """,
                    (active_plan["id"],),
                ).fetchall()

                profile_dict = dict(user_profile)
                replacement_cache = {
                    slot: get_replacement_options(food_rows, profile_dict, slot)
                    for slot in MEAL_SLOTS
                }

                for row in items:
                    row_dict = dict(row)
                    slot = row_dict["meal_slot"]
                    row_dict["replacements"] = [
                        opt for opt in replacement_cache.get(slot, []) if opt["id"] != row_dict["id"]
                    ]
                    days_grouped.setdefault(row_dict["day_number"], []).append(row_dict)
        finally:
            conn.close()

        return render_template(
            "meal_plan.html",
            profile=dict(user_profile) if user_profile else None,
            saved_plans=saved_plans,
            active_plan=active_plan,
            days_grouped=days_grouped,
            disclaimer=EDUCATIONAL_DISCLAIMER,
        )

    @app.route("/meal-plan/replace/<int:item_id>", methods=["POST"])
    @login_required
    def replace_meal_item(item_id):
        user_id = session["user_id"]
        new_food_id = request.form.get("new_food_id", type=int)

        conn = db()
        try:
            item_row = conn.execute(
                """
                SELECT mpi.*, mp.user_id, mp.plan_type
                FROM meal_plan_items mpi
                JOIN meal_plans mp ON mpi.meal_plan_id = mp.id
                WHERE mpi.id = ?
                """,
                (item_id,),
            ).fetchone()

            if not item_row or item_row["user_id"] != user_id:
                abort(403)

            user_profile = conn.execute(
                "SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)
            ).fetchone()
            food_rows = conn.execute("SELECT * FROM food_items").fetchall()
            compatible_options = get_replacement_options(
                food_rows,
                dict(user_profile) if user_profile else {},
                item_row["meal_slot"],
                exclude_food_id=item_row["food_item_id"],
            )

            allowed_ids = {int(opt["id"]) for opt in compatible_options}
            if new_food_id and new_food_id in allowed_ids:
                chosen_id = new_food_id
            elif compatible_options:
                chosen_id = int(compatible_options[0]["id"])
            else:
                flash("No compatible alternative food items are available for this slot.", "warning")
                return redirect(url_for("meal_plan", plan_id=item_row["meal_plan_id"]))

            conn.execute(
                """
                UPDATE meal_plan_items
                SET food_item_id = ?, is_replaced = 1
                WHERE id = ?
                """,
                (chosen_id, item_id),
            )

            # Recompute average daily calories and protein for the saved plan
            totals = conn.execute(
                """
                SELECT mpi.day_number,
                       SUM(fi.calories) AS day_cal,
                       SUM(fi.protein_g) AS day_pro
                FROM meal_plan_items mpi
                JOIN food_items fi ON mpi.food_item_id = fi.id
                WHERE mpi.meal_plan_id = ?
                GROUP BY mpi.day_number
                """,
                (item_row["meal_plan_id"],),
            ).fetchall()
            if totals:
                avg_cal = round(sum(t["day_cal"] for t in totals) / len(totals))
                avg_pro = round(sum(t["day_pro"] for t in totals) / len(totals), 1)
                conn.execute(
                    "UPDATE meal_plans SET total_calories = ?, total_protein_g = ? WHERE id = ?",
                    (avg_cal, avg_pro, item_row["meal_plan_id"]),
                )

            conn.commit()
            flash("Meal replaced and saved in your meal plan!", "success")
            return redirect(url_for("meal_plan", plan_id=item_row["meal_plan_id"]))
        finally:
            conn.close()

    @app.route("/meal-plan/delete/<int:plan_id>", methods=["POST"])
    @login_required
    def delete_meal_plan(plan_id):
        user_id = session["user_id"]
        conn = db()
        try:
            plan = conn.execute(
                "SELECT id, user_id FROM meal_plans WHERE id = ?", (plan_id,)
            ).fetchone()
            if not plan or plan["user_id"] != user_id:
                abort(403)
            conn.execute("DELETE FROM meal_plans WHERE id = ?", (plan_id,))
            conn.commit()
            flash("Saved meal plan deleted.", "success")
        finally:
            conn.close()
        return redirect(url_for("meal_plan"))

    # ------------------------------------------------------------------
    # User Dashboard, Meal/Progress Logs, Feedback & Chart.js Data
    # ------------------------------------------------------------------
    @app.route("/dashboard")
    @login_required
    def dashboard():
        user_id = session["user_id"]
        today_str = date.today().isoformat()
        conn = db()
        try:
            user_profile = conn.execute(
                "SELECT * FROM user_profiles WHERE user_id = ?", (user_id,)
            ).fetchone()
            food_items = conn.execute(
                "SELECT id, name, meal_type, calories, protein_g, carbs_g, fats_g FROM food_items ORDER BY name"
            ).fetchall()

            latest_plan = conn.execute(
                "SELECT * FROM meal_plans WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
                (user_id,),
            ).fetchone()

            suggested_meals = []
            if latest_plan:
                suggested_meals = conn.execute(
                    """
                    SELECT mpi.id AS item_id, mpi.meal_slot, mpi.is_replaced, fi.*
                    FROM meal_plan_items mpi
                    JOIN food_items fi ON mpi.food_item_id = fi.id
                    WHERE mpi.meal_plan_id = ? AND mpi.day_number = 1
                    ORDER BY CASE mpi.meal_slot
                               WHEN 'breakfast' THEN 1
                               WHEN 'lunch' THEN 2
                               WHEN 'snack' THEN 3
                               ELSE 4
                             END
                    """,
                    (latest_plan["id"],),
                ).fetchall()

            recent_logs = conn.execute(
                """
                SELECT * FROM progress_logs
                WHERE user_id = ?
                ORDER BY log_date DESC, id DESC
                LIMIT 12
                """,
                (user_id,),
            ).fetchall()

            today_totals = conn.execute(
                """
                SELECT COALESCE(SUM(calories), 0) AS calories,
                       COALESCE(SUM(protein_g), 0) AS protein_g,
                       COALESCE(SUM(carbs_g), 0) AS carbs_g,
                       COALESCE(SUM(fats_g), 0) AS fats_g
                FROM progress_logs
                WHERE user_id = ? AND log_type = 'meal_log' AND log_date = ?
                """,
                (user_id, today_str),
            ).fetchone()

            today_water = conn.execute(
                """
                SELECT COALESCE(MAX(water_glasses), 0) AS water
                FROM progress_logs
                WHERE user_id = ? AND log_type = 'weight_log' AND log_date = ?
                """,
                (user_id, today_str),
            ).fetchone()["water"]

            calorie_series = conn.execute(
                """
                SELECT log_date, SUM(calories) AS total_calories
                FROM progress_logs
                WHERE user_id = ? AND log_type = 'meal_log'
                GROUP BY log_date
                ORDER BY log_date ASC
                LIMIT 10
                """,
                (user_id,),
            ).fetchall()

            weight_series = conn.execute(
                """
                SELECT log_date, weight_kg
                FROM progress_logs
                WHERE user_id = ? AND log_type = 'weight_log' AND weight_kg IS NOT NULL
                ORDER BY log_date ASC, id ASC
                LIMIT 12
                """,
                (user_id,),
            ).fetchall()

            recent_feedback = conn.execute(
                """
                SELECT f.*, fi.name AS food_name
                FROM feedback f
                LEFT JOIN food_items fi ON f.food_item_id = fi.id
                WHERE f.user_id = ?
                ORDER BY f.created_at DESC
                LIMIT 5
                """,
                (user_id,),
            ).fetchall()
        finally:
            conn.close()

        target_cal = (
            int(user_profile["recommended_calories"])
            if user_profile and user_profile["recommended_calories"]
            else 2000
        )

        chart_payload = {
            "calorieLabels": [row["log_date"] for row in calorie_series],
            "calorieValues": [round(row["total_calories"], 1) for row in calorie_series],
            "calorieTarget": target_cal,
            "weightLabels": [row["log_date"] for row in weight_series],
            "weightValues": [round(row["weight_kg"], 1) for row in weight_series],
            "macroValues": [
                round(today_totals["protein_g"], 1),
                round(today_totals["carbs_g"], 1),
                round(today_totals["fats_g"], 1),
            ],
        }

        return render_template(
            "dashboard.html",
            profile=dict(user_profile) if user_profile else None,
            bmi_category=(
                get_bmi_category(user_profile["bmi"])
                if user_profile and user_profile["bmi"]
                else None
            ),
            food_items=food_items,
            latest_plan=latest_plan,
            suggested_meals=suggested_meals,
            recent_logs=recent_logs,
            today_totals=today_totals,
            today_water=today_water,
            today_str=today_str,
            target_cal=target_cal,
            recent_feedback=recent_feedback,
            chart_payload_json=json.dumps(chart_payload),
            disclaimer=EDUCATIONAL_DISCLAIMER,
        )

    @app.route("/dashboard/log-meal", methods=["POST"])
    @login_required
    def log_meal():
        user_id = session["user_id"]
        food_item_id = request.form.get("food_item_id", type=int)
        meal_slot = request.form.get("meal_slot", "lunch").strip().lower()
        log_date = request.form.get("log_date") or date.today().isoformat()
        notes = request.form.get("notes", "").strip()

        if meal_slot not in MEAL_SLOTS:
            meal_slot = "lunch"

        conn = db()
        try:
            if food_item_id:
                food = conn.execute(
                    "SELECT * FROM food_items WHERE id = ?", (food_item_id,)
                ).fetchone()
                if not food:
                    flash("Selected food item not found.", "error")
                    return redirect(url_for("dashboard"))
                meal_name = food["name"]
                calories = float(food["calories"])
                protein_g = float(food["protein_g"])
                carbs_g = float(food["carbs_g"])
                fats_g = float(food["fats_g"])
            else:
                meal_name = request.form.get("custom_meal_name", "").strip()
                try:
                    calories = float(request.form.get("custom_calories", 0))
                    protein_g = float(request.form.get("custom_protein", 0) or 0)
                    carbs_g = float(request.form.get("custom_carbs", 0) or 0)
                    fats_g = float(request.form.get("custom_fats", 0) or 0)
                except ValueError:
                    flash("Please enter valid numeric nutrition values.", "error")
                    return redirect(url_for("dashboard"))

                if not meal_name or calories <= 0:
                    flash("Please select a food item or enter a custom meal name and calories.", "error")
                    return redirect(url_for("dashboard"))

            conn.execute(
                """
                INSERT INTO progress_logs (
                    user_id, log_date, log_type, food_item_id, meal_slot,
                    meal_name, calories, protein_g, carbs_g, fats_g, notes
                ) VALUES (?, ?, 'meal_log', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    log_date,
                    food_item_id,
                    meal_slot,
                    meal_name,
                    calories,
                    protein_g,
                    carbs_g,
                    fats_g,
                    notes,
                ),
            )
            conn.commit()
            flash(f"Logged '{meal_name}' ({int(calories)} kcal).", "success")
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    @app.route("/dashboard/log-progress", methods=["POST"])
    @login_required
    def log_progress():
        user_id = session["user_id"]
        log_date = request.form.get("log_date") or date.today().isoformat()
        notes = request.form.get("notes", "").strip()

        raw_weight = request.form.get("weight_kg", "").strip()
        raw_water = request.form.get("water_glasses", "0").strip()

        try:
            weight_kg = float(raw_weight) if raw_weight else None
            if weight_kg is not None and not (30 <= weight_kg <= 250):
                flash("Weight must be between 30 kg and 250 kg.", "error")
                return redirect(url_for("dashboard"))
            water_glasses = int(raw_water or 0)
            if not (0 <= water_glasses <= 30):
                flash("Water intake glasses must be between 0 and 30.", "error")
                return redirect(url_for("dashboard"))
        except ValueError:
            flash("Please enter valid numbers for weight and water intake.", "error")
            return redirect(url_for("dashboard"))

        conn = db()
        try:
            conn.execute(
                """
                INSERT INTO progress_logs (
                    user_id, log_date, log_type, weight_kg, water_glasses, notes
                ) VALUES (?, ?, 'weight_log', ?, ?, ?)
                """,
                (user_id, log_date, weight_kg, water_glasses, notes),
            )
            conn.commit()
            flash("Progress entry saved to SQLite!", "success")
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    @app.route("/dashboard/feedback", methods=["POST"])
    @login_required
    def submit_feedback():
        user_id = session["user_id"]
        food_item_id = request.form.get("food_item_id", type=int)
        comment = request.form.get("comment", "").strip()
        try:
            rating = int(request.form.get("rating", 0))
        except ValueError:
            rating = 0

        if not (1 <= rating <= 5) or len(comment) < 3:
            flash("Please select a rating (1-5) and enter a short comment.", "error")
            return redirect(url_for("dashboard"))

        conn = db()
        try:
            conn.execute(
                """
                INSERT INTO feedback (user_id, food_item_id, rating, comment)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, food_item_id, rating, comment),
            )
            conn.commit()
            flash("Thank you! Your feedback has been saved.", "success")
        finally:
            conn.close()

        return redirect(url_for("dashboard"))

    # ------------------------------------------------------------------
    # Admin Panel (Role-Based Authorization + Food CRUD + Users & Stats)
    # ------------------------------------------------------------------
    @app.route("/admin")
    @admin_required
    def admin_panel():
        conn = db()
        try:
            stats = {
                "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                "foods": conn.execute("SELECT COUNT(*) FROM food_items").fetchone()[0],
                "meal_plans": conn.execute("SELECT COUNT(*) FROM meal_plans").fetchone()[0],
                "progress_logs": conn.execute("SELECT COUNT(*) FROM progress_logs").fetchone()[0],
                "feedback": conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0],
            }
            foods = conn.execute(
                "SELECT * FROM food_items ORDER BY meal_type, name"
            ).fetchall()
            users = conn.execute(
                """
                SELECT u.id, u.full_name, u.email, u.role, u.created_at,
                       up.fitness_goal, up.dietary_preference, up.recommended_calories
                FROM users u
                LEFT JOIN user_profiles up ON u.id = up.user_id
                ORDER BY u.created_at DESC
                """
            ).fetchall()
            feedback_rows = conn.execute(
                """
                SELECT f.*, u.full_name AS user_name, fi.name AS food_name
                FROM feedback f
                JOIN users u ON f.user_id = u.id
                LEFT JOIN food_items fi ON f.food_item_id = fi.id
                ORDER BY f.created_at DESC
                LIMIT 15
                """
            ).fetchall()
        finally:
            conn.close()

        return render_template(
            "admin.html",
            stats=stats,
            foods=foods,
            users=users,
            feedback_rows=feedback_rows,
            meal_slots=MEAL_SLOTS,
            dietary_options=DIETARY_OPTIONS,
        )

    @app.route("/admin/foods/add", methods=["POST"])
    @admin_required
    def admin_add_food():
        data, errors = _validate_food_form(request.form)
        if errors:
            for err in errors:
                flash(err, "error")
            return redirect(url_for("admin_panel")), 400 if request.is_json else 302

        conn = db()
        try:
            existing = conn.execute(
                "SELECT id FROM food_items WHERE LOWER(name) = LOWER(?)", (data["name"],)
            ).fetchone()
            if existing:
                flash("A food item with that name already exists.", "error")
                return redirect(url_for("admin_panel"))

            conn.execute(
                """
                INSERT INTO food_items (
                    name, meal_type, dietary_type, calories, protein_g, carbs_g,
                    fats_g, fiber_g, allergens, ingredients, goal_tags, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["name"],
                    data["meal_type"],
                    data["dietary_type"],
                    data["calories"],
                    data["protein_g"],
                    data["carbs_g"],
                    data["fats_g"],
                    data["fiber_g"],
                    data["allergens"],
                    data["ingredients"],
                    data["goal_tags"],
                    data["description"],
                ),
            )
            conn.commit()
            flash(f"Added food item '{data['name']}'.", "success")
        finally:
            conn.close()
        return redirect(url_for("admin_panel"))

    @app.route("/admin/foods/<int:food_id>/edit", methods=["POST"])
    @admin_required
    def admin_edit_food(food_id):
        data, errors = _validate_food_form(request.form)
        if errors:
            for err in errors:
                flash(err, "error")
            return redirect(url_for("admin_panel"))

        conn = db()
        try:
            target = conn.execute("SELECT id FROM food_items WHERE id = ?", (food_id,)).fetchone()
            if not target:
                flash("Food item not found.", "error")
                return redirect(url_for("admin_panel"))

            conn.execute(
                """
                UPDATE food_items
                SET name = ?, meal_type = ?, dietary_type = ?, calories = ?,
                    protein_g = ?, carbs_g = ?, fats_g = ?, fiber_g = ?,
                    allergens = ?, ingredients = ?, goal_tags = ?, description = ?
                WHERE id = ?
                """,
                (
                    data["name"],
                    data["meal_type"],
                    data["dietary_type"],
                    data["calories"],
                    data["protein_g"],
                    data["carbs_g"],
                    data["fats_g"],
                    data["fiber_g"],
                    data["allergens"],
                    data["ingredients"],
                    data["goal_tags"],
                    data["description"],
                    food_id,
                ),
            )
            conn.commit()
            flash(f"Updated food item '{data['name']}'.", "success")
        finally:
            conn.close()
        return redirect(url_for("admin_panel"))

    @app.route("/admin/foods/<int:food_id>/delete", methods=["POST"])
    @admin_required
    def admin_delete_food(food_id):
        conn = db()
        try:
            conn.execute("DELETE FROM food_items WHERE id = ?", (food_id,))
            conn.commit()
            flash("Food item deleted.", "success")
        finally:
            conn.close()
        return redirect(url_for("admin_panel"))

    # ------------------------------------------------------------------
    # Error Handlers
    # ------------------------------------------------------------------
    @app.errorhandler(403)
    def forbidden(_err):
        return (
            render_template(
                "error.html",
                code=403,
                title="Administrator Access Required",
                message="You do not have permission to view this page. Please sign in with an administrator account.",
            ),
            403,
        )

    @app.errorhandler(404)
    def not_found(_err):
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not Found",
                message="The page you requested does not exist.",
            ),
            404,
        )

    return app


def _validate_food_form(form):
    """Validate Admin food item add/edit form fields."""
    errors = []
    name = (form.get("name") or "").strip()
    meal_type = (form.get("meal_type") or "").strip().lower()
    dietary_type = (form.get("dietary_type") or "").strip().lower()

    if len(name) < 2:
        errors.append("Food name must be at least 2 characters.")
    if meal_type not in MEAL_SLOTS:
        errors.append("Invalid meal slot.")
    if dietary_type not in DIETARY_OPTIONS:
        errors.append("Invalid dietary type.")

    try:
        calories = float(form.get("calories", 0))
        protein_g = float(form.get("protein_g", 0))
        carbs_g = float(form.get("carbs_g", 0))
        fats_g = float(form.get("fats_g", 0))
        fiber_g = float(form.get("fiber_g", 0) or 0)
        if calories <= 0 or protein_g < 0 or carbs_g < 0 or fats_g < 0 or fiber_g < 0:
            errors.append("Nutrition values must be valid non-negative numbers (calories > 0).")
    except ValueError:
        errors.append("Calories and macros must be numeric.")
        calories = protein_g = carbs_g = fats_g = fiber_g = 0.0

    cleaned = {
        "name": name,
        "meal_type": meal_type,
        "dietary_type": dietary_type,
        "calories": calories,
        "protein_g": protein_g,
        "carbs_g": carbs_g,
        "fats_g": fats_g,
        "fiber_g": fiber_g,
        "allergens": (form.get("allergens") or "none").strip().lower() or "none",
        "ingredients": (form.get("ingredients") or "").strip().lower(),
        "goal_tags": (form.get("goal_tags") or "balanced_health").strip().lower(),
        "description": (form.get("description") or "").strip(),
    }
    return cleaned, errors


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=False)
