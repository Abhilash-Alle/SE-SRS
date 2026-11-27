"""Educational nutrition calculations (BMI, BMR, TDEE) with input validation."""

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

ACTIVITY_LABELS = {
    "sedentary": "Sedentary (little or no exercise)",
    "light": "Lightly Active (1-3 days/week)",
    "moderate": "Moderately Active (3-5 days/week)",
    "active": "Very Active (6-7 days/week)",
    "very_active": "Extra Active (intense daily training)",
}

GOAL_LABELS = {
    "weight_loss": "Gradual Weight Management",
    "maintenance": "Weight Maintenance",
    "muscle_gain": "Muscle & Strength",
    "balanced_health": "Balanced Nutrition",
}

DIETARY_OPTIONS = ("vegetarian", "vegan", "eggetarian", "non-vegetarian")
GENDER_OPTIONS = ("male", "female", "other")

EDUCATIONAL_DISCLAIMER = (
    "These BMI, BMR, TDEE, and daily calorie figures are general educational "
    "estimates based on standard formulas (Mifflin-St Jeor) and are not medical "
    "or clinical nutrition advice."
)


def validate_profile_inputs(data):
    """Validate and normalize user profile fields. Returns (cleaned_data, errors)."""
    errors = []
    cleaned = {}

    try:
        age = int(data.get("age", 0))
        if not (15 <= age <= 100):
            errors.append("Age must be between 15 and 100 years.")
        cleaned["age"] = age
    except (TypeError, ValueError):
        errors.append("Please enter a valid whole number for age.")

    gender = str(data.get("gender", "")).strip().lower()
    if gender not in GENDER_OPTIONS:
        errors.append("Please select a valid gender option.")
    cleaned["gender"] = gender

    try:
        height_cm = float(data.get("height_cm", 0))
        if not (100 <= height_cm <= 250):
            errors.append("Height must be between 100 cm and 250 cm.")
        cleaned["height_cm"] = round(height_cm, 1)
    except (TypeError, ValueError):
        errors.append("Please enter a valid number for height (cm).")

    try:
        weight_kg = float(data.get("weight_kg", 0))
        if not (30 <= weight_kg <= 250):
            errors.append("Weight must be between 30 kg and 250 kg.")
        cleaned["weight_kg"] = round(weight_kg, 1)
    except (TypeError, ValueError):
        errors.append("Please enter a valid number for weight (kg).")

    activity_level = str(data.get("activity_level", "")).strip().lower()
    if activity_level not in ACTIVITY_MULTIPLIERS:
        errors.append("Please select a valid activity level.")
    cleaned["activity_level"] = activity_level

    fitness_goal = str(data.get("fitness_goal", "")).strip().lower()
    if fitness_goal not in GOAL_LABELS:
        errors.append("Please select a valid fitness goal.")
    cleaned["fitness_goal"] = fitness_goal

    dietary_preference = str(data.get("dietary_preference", "")).strip().lower()
    if dietary_preference not in DIETARY_OPTIONS:
        errors.append("Please select a valid dietary preference.")
    cleaned["dietary_preference"] = dietary_preference

    cleaned["allergies"] = _normalize_csv_terms(data.get("allergies", ""))
    cleaned["disliked_foods"] = _normalize_csv_terms(data.get("disliked_foods", ""))

    return cleaned, errors


def _normalize_csv_terms(raw_value):
    """Normalize comma-separated terms (or list) into a clean comma-separated string."""
    if isinstance(raw_value, list):
        tokens = raw_value
    else:
        tokens = str(raw_value or "").replace(";", ",").split(",")

    seen = []
    for token in tokens:
        item = token.strip().lower()
        if item and item != "none" and item not in seen:
            seen.append(item)
    return ", ".join(seen)


def get_bmi_category(bmi):
    """Return standard adult BMI category label."""
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25.0:
        return "Normal Weight"
    if bmi < 30.0:
        return "Overweight"
    return "Obesity"


def calculate_nutrition_metrics(age, gender, height_cm, weight_kg, activity_level, fitness_goal):
    """
    Calculate educational BMI, BMR (Mifflin-St Jeor), TDEE, and a balanced
    non-restrictive daily calorie estimate.
    """
    height_m = height_cm / 100.0
    bmi = round(weight_kg / (height_m ** 2), 1)
    bmi_category = get_bmi_category(bmi)

    base_bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age)
    if gender == "male":
        bmr = base_bmr + 5.0
    elif gender == "female":
        bmr = base_bmr - 161.0
    else:
        bmr = base_bmr - 78.0
    bmr = round(bmr, 0)

    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level, 1.375)
    tdee = round(bmr * multiplier, 0)

    # Non-restrictive educational calorie bounds: never prescribe unsafe low targets
    safe_minimum = 1600.0 if gender == "male" else 1400.0
    if fitness_goal == "weight_loss":
        recommended = max(tdee - 350.0, safe_minimum)
    elif fitness_goal == "muscle_gain":
        recommended = tdee + 250.0
    else:
        recommended = max(tdee, safe_minimum)

    recommended = round(recommended, 0)

    return {
        "bmi": bmi,
        "bmi_category": bmi_category,
        "bmr": int(bmr),
        "tdee": int(tdee),
        "recommended_calories": int(recommended),
        "disclaimer": EDUCATIONAL_DISCLAIMER,
    }
