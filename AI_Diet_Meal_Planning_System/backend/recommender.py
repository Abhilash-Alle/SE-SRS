"""Pandas & NumPy meal filtering, ranking, plan generation, and replacement engine."""

import numpy as np
import pandas as pd


MEAL_SLOTS = ("breakfast", "lunch", "snack", "dinner")

SLOT_CALORIE_SHARES = {
    "breakfast": 0.25,
    "lunch": 0.35,
    "snack": 0.15,
    "dinner": 0.25,
}

# Dietary inclusion rules: each preference permits itself and stricter plant-based options
ALLOWED_DIETS = {
    "vegan": {"vegan"},
    "vegetarian": {"vegan", "vegetarian"},
    "eggetarian": {"vegan", "vegetarian", "eggetarian"},
    "non-vegetarian": {"vegan", "vegetarian", "eggetarian", "non-vegetarian"},
}

# Common ingredient synonyms so allergy checks catch unlisted ingredients too
ALLERGEN_SYNONYMS = {
    "dairy": ("dairy", "milk", "cheese", "paneer", "yogurt", "feta", "butter", "cream", "raita"),
    "nuts": ("nuts", "almond", "walnut", "cashew", "pistachio", "hazelnut", "pecan"),
    "peanuts": ("peanut", "peanuts"),
    "gluten": ("gluten", "wheat", "bread", "farro", "couscous", "roti", "multigrain flour"),
    "soy": ("soy", "tofu", "edamame", "tempeh"),
    "eggs": ("egg", "eggs", "omelette"),
    "fish": ("fish", "salmon", "tuna", "cod"),
    "shellfish": ("shellfish", "shrimp", "prawn", "crab", "lobster"),
}


def _split_terms(raw_text):
    return [t.strip().lower() for t in str(raw_text or "").replace(";", ",").split(",") if t.strip()]


def _row_matches_blocked_terms(row, allergy_terms, disliked_terms):
    """Return True if a food row violates any allergy or disliked food term."""
    allergen_text = str(row.get("allergens", "") or "").lower()
    ingredient_text = str(row.get("ingredients", "") or "").lower()
    name_text = str(row.get("name", "") or "").lower()
    # Normalize plant-based milks so they are not misclassified as dairy milk
    dairy_safe_ingredients = (
        ingredient_text.replace("oat milk", "oat beverage")
        .replace("coconut milk", "coconut beverage")
        .replace("soy milk", "soy beverage")
        .replace("almond milk", "almond beverage")
    )
    combined_text = f"{allergen_text} {dairy_safe_ingredients} {name_text}"

    for allergy in allergy_terms:
        if allergy == "none":
            continue
        keywords = ALLERGEN_SYNONYMS.get(allergy, (allergy,))
        if any(keyword in combined_text for keyword in keywords):
            return True

    for dislike in disliked_terms:
        if dislike in name_text or dislike in ingredient_text:
            return True

    return False


def filter_compatible_foods(food_rows, dietary_preference, allergies="", disliked_foods=""):
    """
    Filter SQLite food rows with Pandas based on dietary preference,
    allergies, and disliked foods.
    """
    if not food_rows:
        return pd.DataFrame()

    df = pd.DataFrame([dict(row) for row in food_rows])
    allowed = ALLOWED_DIETS.get((dietary_preference or "vegetarian").lower(), {"vegetarian", "vegan"})
    df = df[df["dietary_type"].str.lower().isin(allowed)].copy()

    if df.empty:
        return df

    allergy_terms = _split_terms(allergies)
    disliked_terms = _split_terms(disliked_foods)

    if allergy_terms or disliked_terms:
        blocked_mask = df.apply(
            lambda row: _row_matches_blocked_terms(row, allergy_terms, disliked_terms),
            axis=1,
        )
        df = df[~blocked_mask].copy()

    return df


def rank_candidates_for_slot(df, slot, target_calories, fitness_goal, usage_counts=None):
    """
    Rank filtered foods for a specific meal slot using NumPy numeric scoring.
    Higher score = closer calorie match + goal suitability + variety bonus.
    """
    slot_df = df[df["meal_type"].str.lower() == slot].copy()
    if slot_df.empty:
        return slot_df

    slot_target = float(target_calories) * SLOT_CALORIE_SHARES[slot]
    calories = slot_df["calories"].to_numpy(dtype=float)
    protein = slot_df["protein_g"].to_numpy(dtype=float)

    # Calorie fit score (0..60 points)
    calorie_diff = np.abs(calories - slot_target)
    calorie_score = np.maximum(0.0, 60.0 - (calorie_diff / max(slot_target, 1.0)) * 55.0)

    # Protein & goal alignment score
    if fitness_goal in ("muscle_gain", "weight_loss"):
        protein_score = np.minimum(protein * 0.9, 30.0)
    else:
        protein_score = np.minimum(protein * 0.55, 20.0)

    goal_bonus = slot_df["goal_tags"].str.lower().apply(
        lambda tags: 12.0 if (fitness_goal or "") in str(tags) else 0.0
    ).to_numpy(dtype=float)

    # Penalize repeats in multi-day plans to encourage variety
    usage_counts = usage_counts or {}
    repeat_penalty = np.array(
        [usage_counts.get(int(fid), 0) * 18.0 for fid in slot_df["id"]],
        dtype=float,
    )

    slot_df["match_score"] = np.round(calorie_score + protein_score + goal_bonus - repeat_penalty, 2)
    return slot_df.sort_values(by=["match_score", "protein_g"], ascending=[False, False]).reset_index(drop=True)


def generate_meal_plan(food_rows, profile, plan_type="daily"):
    """
    Generate a daily (1 day) or weekly (7 days) meal plan using preference
    filtering and NumPy scoring.
    """
    plan_type = "weekly" if str(plan_type).lower() == "weekly" else "daily"
    num_days = 7 if plan_type == "weekly" else 1

    target_calories = float(profile.get("recommended_calories") or profile.get("tdee") or 2000)
    fitness_goal = (profile.get("fitness_goal") or "balanced_health").lower()

    compatible_df = filter_compatible_foods(
        food_rows=food_rows,
        dietary_preference=profile.get("dietary_preference", "vegetarian"),
        allergies=profile.get("allergies", ""),
        disliked_foods=profile.get("disliked_foods", ""),
    )

    days = []
    missing_slots = set()
    usage_counts = {}

    for day_num in range(1, num_days + 1):
        day_meals = {}
        day_calories = 0.0
        day_protein = 0.0

        for slot in MEAL_SLOTS:
            ranked = rank_candidates_for_slot(
                compatible_df,
                slot=slot,
                target_calories=target_calories,
                fitness_goal=fitness_goal,
                usage_counts=usage_counts,
            )
            if ranked.empty:
                missing_slots.add(slot)
                day_meals[slot] = None
                continue

            chosen = ranked.iloc[0].to_dict()
            food_id = int(chosen["id"])
            usage_counts[food_id] = usage_counts.get(food_id, 0) + 1

            day_meals[slot] = chosen
            day_calories += float(chosen["calories"])
            day_protein += float(chosen["protein_g"])

        days.append(
            {
                "day_number": day_num,
                "meals": day_meals,
                "day_calories": round(day_calories),
                "day_protein_g": round(day_protein, 1),
            }
        )

    avg_calories = round(sum(d["day_calories"] for d in days) / max(len(days), 1))
    avg_protein = round(sum(d["day_protein_g"] for d in days) / max(len(days), 1), 1)

    return {
        "plan_type": plan_type,
        "days": days,
        "avg_daily_calories": avg_calories,
        "avg_daily_protein_g": avg_protein,
        "missing_slots": sorted(missing_slots),
        "compatible_count": int(len(compatible_df)),
    }


def get_replacement_options(food_rows, profile, slot, exclude_food_id=None):
    """Return compatible alternative meals for replacing a specific meal slot."""
    compatible_df = filter_compatible_foods(
        food_rows=food_rows,
        dietary_preference=profile.get("dietary_preference", "vegetarian"),
        allergies=profile.get("allergies", ""),
        disliked_foods=profile.get("disliked_foods", ""),
    )
    if compatible_df.empty:
        return []

    target_calories = float(profile.get("recommended_calories") or profile.get("tdee") or 2000)
    fitness_goal = (profile.get("fitness_goal") or "balanced_health").lower()

    ranked = rank_candidates_for_slot(
        compatible_df,
        slot=slot.lower(),
        target_calories=target_calories,
        fitness_goal=fitness_goal,
    )
    if exclude_food_id is not None and not ranked.empty:
        filtered = ranked[ranked["id"] != int(exclude_food_id)]
        if not filtered.empty:
            ranked = filtered

    return ranked.to_dict(orient="records")
