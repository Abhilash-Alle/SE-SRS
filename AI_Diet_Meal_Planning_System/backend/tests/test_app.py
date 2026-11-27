"""End-to-end automated tests for NutriPlan AI backend & routes."""

import os
import tempfile
import unittest

from backend.app import create_app
from backend.database import get_db_connection
from backend.nutrition import calculate_nutrition_metrics


class NutriPlanTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_nutriplan.db")
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": self.db_path,
                "SECRET_KEY": "test-secret-key",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _register_user(self, name="Riya Verma", email="riya@example.com", password="Password123"):
        return self.client.post(
            "/register",
            data={
                "full_name": name,
                "email": email,
                "password": password,
                "confirm_password": password,
            },
            follow_redirects=True,
        )

    def _login(self, email, password):
        return self.client.post(
            "/login",
            data={"email": email, "password": password},
            follow_redirects=True,
        )

    def test_01_database_schema_and_seed_data(self):
        conn = get_db_connection(self.db_path)
        try:
            tables = {
                row["name"]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            expected_tables = {
                "users",
                "user_profiles",
                "food_items",
                "meal_plans",
                "meal_plan_items",
                "feedback",
                "progress_logs",
            }
            self.assertTrue(expected_tables.issubset(tables))
            food_count = conn.execute("SELECT COUNT(*) FROM food_items").fetchone()[0]
            self.assertGreaterEqual(food_count, 20)
            admin = conn.execute(
                "SELECT role FROM users WHERE email = 'admin@nutriplan.ai'"
            ).fetchone()
            self.assertIsNotNone(admin)
            self.assertEqual(admin["role"], "admin")
        finally:
            conn.close()

    def test_02_homepage_preserved_and_routes_connected(self):
        with self.client.get("/") as resp:
            self.assertEqual(resp.status_code, 200)
            html = resp.get_data(as_text=True)
        self.assertIn("Eat Better.", html)
        self.assertIn("NutriPlan", html)
        self.assertIn("/login", html)
        self.assertIn("/register", html)

    def test_03_registration_login_logout_and_duplicate_check(self):
        # Register user
        resp = self._register_user()
        self.assertEqual(resp.status_code, 200)
        self.assertIn("Your Nutrition Profile", resp.get_data(as_text=True))

        # Check /api/auth/me reflects active session
        me = self.client.get("/api/auth/me").get_json()
        self.assertTrue(me["authenticated"])
        self.assertEqual(me["user"]["email"], "riya@example.com")

        # Logout
        logout_resp = self.client.get("/logout", follow_redirects=True)
        self.assertEqual(logout_resp.status_code, 200)
        me_after = self.client.get("/api/auth/me").get_json()
        self.assertFalse(me_after["authenticated"])

        # Duplicate registration fails with 400
        dup_resp = self._register_user()
        self.assertEqual(dup_resp.status_code, 400)
        self.assertIn("already exists", dup_resp.get_data(as_text=True))

        # Invalid password rejected
        bad_login = self._login("riya@example.com", "WrongPass")
        self.assertEqual(bad_login.status_code, 401)

        # Valid login succeeds
        good_login = self._login("riya@example.com", "Password123")
        self.assertEqual(good_login.status_code, 200)
        self.assertIn("Welcome, Riya Verma", good_login.get_data(as_text=True))

    def test_04_profile_save_and_non_restrictive_nutrition_calculations(self):
        self._register_user()
        resp = self.client.post(
            "/profile",
            data={
                "age": "24",
                "gender": "female",
                "height_cm": "165",
                "weight_kg": "62",
                "activity_level": "moderate",
                "fitness_goal": "weight_loss",
                "dietary_preference": "vegetarian",
                "allergy_checks": ["dairy", "nuts"],
                "allergies_custom": "",
                "disliked_foods": "olives, mushrooms",
            },
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("educational estimates", html.lower())

        # Verify persisted in SQLite
        conn = get_db_connection(self.db_path)
        try:
            row = conn.execute(
                "SELECT * FROM user_profiles ORDER BY id DESC LIMIT 1"
            ).fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["dietary_preference"], "vegetarian")
            self.assertEqual(row["allergies"], "dairy, nuts")
            self.assertGreaterEqual(row["recommended_calories"], 1400)
        finally:
            conn.close()

        # Verify non-restrictive floor on small body input
        safe_metrics = calculate_nutrition_metrics(
            age=22,
            gender="female",
            height_cm=150,
            weight_kg=45,
            activity_level="sedentary",
            fitness_goal="weight_loss",
        )
        self.assertGreaterEqual(safe_metrics["recommended_calories"], 1400)

    def test_05_meal_recommendation_allergy_preference_filtering_and_replacement(self):
        self._register_user(email="vegan@example.com")
        self.client.post(
            "/profile",
            data={
                "age": "26",
                "gender": "male",
                "height_cm": "178",
                "weight_kg": "72",
                "activity_level": "moderate",
                "fitness_goal": "balanced_health",
                "dietary_preference": "vegan",
                "allergy_checks": ["nuts", "peanuts", "soy"],
                "allergies_custom": "",
                "disliked_foods": "khichdi",
            },
            follow_redirects=True,
        )

        # Generate daily meal plan
        gen_resp = self.client.post(
            "/meal-plan",
            data={"plan_type": "daily", "plan_name": "Vegan Safe Plan"},
            follow_redirects=True,
        )
        self.assertEqual(gen_resp.status_code, 200)
        self.assertIn("Vegan Safe Plan", gen_resp.get_data(as_text=True))

        # Verify saved items obey vegan + nut-free + peanut-free + soy-free rules
        conn = get_db_connection(self.db_path)
        try:
            items = conn.execute(
                """
                SELECT mpi.id AS item_id, mpi.meal_slot, fi.name, fi.dietary_type, fi.allergens, fi.ingredients
                FROM meal_plan_items mpi
                JOIN food_items fi ON mpi.food_item_id = fi.id
                """
            ).fetchall()
            self.assertEqual(len(items), 4)
            for item in items:
                self.assertEqual(item["dietary_type"], "vegan")
                combined = f"{item['allergens']} {item['ingredients']} {item['name']}".lower()
                for forbidden in ("dairy", "paneer", "egg", "chicken", "fish", "tofu", "soy", "almond", "peanut"):
                    self.assertNotIn(forbidden, combined)

            first_item = items[0]
            old_name = first_item["name"]
            item_id = first_item["item_id"]
        finally:
            conn.close()

        # Replace the first meal item and verify persistence
        replace_resp = self.client.post(
            f"/meal-plan/replace/{item_id}",
            data={},
            follow_redirects=True,
        )
        self.assertEqual(replace_resp.status_code, 200)
        self.assertIn("Meal replaced and saved", replace_resp.get_data(as_text=True))

        conn = get_db_connection(self.db_path)
        try:
            updated = conn.execute(
                """
                SELECT mpi.is_replaced, fi.name
                FROM meal_plan_items mpi
                JOIN food_items fi ON mpi.food_item_id = fi.id
                WHERE mpi.id = ?
                """,
                (item_id,),
            ).fetchone()
            self.assertEqual(updated["is_replaced"], 1)
            self.assertNotEqual(updated["name"], old_name)
        finally:
            conn.close()

        # Generate weekly meal plan (7 days * 4 slots = 28 items)
        weekly_resp = self.client.post(
            "/meal-plan",
            data={"plan_type": "weekly", "plan_name": "7-Day Plan"},
            follow_redirects=True,
        )
        self.assertEqual(weekly_resp.status_code, 200)
        self.assertIn("Day 7", weekly_resp.get_data(as_text=True))

    def test_06_dashboard_logging_and_feedback(self):
        self._register_user(email="tracker@example.com")

        # Log a meal
        meal_resp = self.client.post(
            "/dashboard/log-meal",
            data={
                "log_date": "2026-11-26",
                "meal_slot": "breakfast",
                "custom_meal_name": "Besan Chilla",
                "custom_calories": "320",
                "custom_protein": "16",
                "custom_carbs": "38",
                "custom_fats": "9",
            },
            follow_redirects=True,
        )
        self.assertEqual(meal_resp.status_code, 200)
        self.assertIn("Besan Chilla", meal_resp.get_data(as_text=True))

        # Log weight & water
        prog_resp = self.client.post(
            "/dashboard/log-progress",
            data={"log_date": "2026-11-26", "weight_kg": "68.5", "water_glasses": "8", "notes": "Felt energetic"},
            follow_redirects=True,
        )
        self.assertEqual(prog_resp.status_code, 200)
        self.assertIn("68.5 kg", prog_resp.get_data(as_text=True))

        # Submit feedback
        fb_resp = self.client.post(
            "/dashboard/feedback",
            data={"rating": "5", "comment": "Very balanced breakfast option!"},
            follow_redirects=True,
        )
        self.assertEqual(fb_resp.status_code, 200)
        self.assertIn("Very balanced breakfast option!", fb_resp.get_data(as_text=True))

    def test_07_admin_authorization_and_food_crud(self):
        # Regular user must receive 403 Forbidden on /admin
        self._register_user(email="regular@example.com")
        denied = self.client.get("/admin")
        self.assertEqual(denied.status_code, 403)
        self.client.get("/logout")

        # Admin login succeeds
        admin_login = self._login("admin@nutriplan.ai", "Admin@123")
        self.assertEqual(admin_login.status_code, 200)
        self.assertIn("NutriPlan AI Admin Panel", admin_login.get_data(as_text=True))

        # Admin adds a food item
        add_resp = self.client.post(
            "/admin/foods/add",
            data={
                "name": "Millet Vegetable Upma",
                "meal_type": "breakfast",
                "dietary_type": "vegan",
                "calories": "315",
                "protein_g": "9.5",
                "carbs_g": "52",
                "fats_g": "7",
                "fiber_g": "6",
                "allergens": "none",
                "ingredients": "millet,carrots,peas,mustard seeds",
                "goal_tags": "balanced_health,weight_loss",
                "description": "Savory millet breakfast.",
            },
            follow_redirects=True,
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertIn("Millet Vegetable Upma", add_resp.get_data(as_text=True))

        conn = get_db_connection(self.db_path)
        try:
            food = conn.execute(
                "SELECT id FROM food_items WHERE name = 'Millet Vegetable Upma'"
            ).fetchone()
            self.assertIsNotNone(food)
            food_id = food["id"]
        finally:
            conn.close()

        # Admin edits the food item
        edit_resp = self.client.post(
            f"/admin/foods/{food_id}/edit",
            data={
                "name": "Millet Vegetable Upma Updated",
                "meal_type": "breakfast",
                "dietary_type": "vegan",
                "calories": "330",
                "protein_g": "11",
                "carbs_g": "54",
                "fats_g": "7.5",
                "fiber_g": "6.5",
                "allergens": "none",
                "ingredients": "millet,carrots,peas",
                "goal_tags": "balanced_health",
                "description": "Updated savory millet breakfast.",
            },
            follow_redirects=True,
        )
        self.assertEqual(edit_resp.status_code, 200)
        self.assertIn("Millet Vegetable Upma Updated", edit_resp.get_data(as_text=True))

        # Admin deletes the food item
        del_resp = self.client.post(
            f"/admin/foods/{food_id}/delete",
            follow_redirects=True,
        )
        self.assertEqual(del_resp.status_code, 200)
        conn = get_db_connection(self.db_path)
        try:
            deleted = conn.execute(
                "SELECT id FROM food_items WHERE id = ?", (food_id,)
            ).fetchone()
            self.assertIsNone(deleted)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
