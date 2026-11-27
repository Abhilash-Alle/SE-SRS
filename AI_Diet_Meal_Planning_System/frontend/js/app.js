/**
 * NutriPlan AI — Application Pages Script
 * Handles Chart.js dashboard visualizations and Admin food edit modal.
 */

document.addEventListener("DOMContentLoaded", () => {
  initDashboardCharts();
  initAdminFoodEditor();
});

function initDashboardCharts() {
  const payloadEl = document.getElementById("dashboardChartData");
  if (!payloadEl || typeof Chart === "undefined") return;

  let data;
  try {
    data = JSON.parse(payloadEl.textContent);
  } catch (err) {
    return;
  }

  const primaryGreen = "#244D3B";
  const secondaryGreen = "#6F9879";
  const softSage = "#E8F0E7";

  // 1. Daily Calorie Intake Chart
  const calCanvas = document.getElementById("calorieChart");
  if (calCanvas) {
    const labels = data.calorieLabels.length ? data.calorieLabels : ["No Logs Yet"];
    const values = data.calorieValues.length ? data.calorieValues : [0];
    const targetLine = labels.map(() => data.calorieTarget);

    new Chart(calCanvas, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "Logged Calories (kcal)",
            data: values,
            backgroundColor: secondaryGreen,
            borderRadius: 6,
          },
          {
            label: "Estimated Target (kcal)",
            data: targetLine,
            type: "line",
            borderColor: primaryGreen,
            borderDash: [5, 5],
            pointRadius: 0,
            fill: false,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { y: { beginAtZero: true } },
      },
    });
  }

  // 2. Weight Progress Chart
  const weightCanvas = document.getElementById("weightChart");
  if (weightCanvas) {
    const labels = data.weightLabels.length ? data.weightLabels : ["No Weight Logs"];
    const values = data.weightValues.length ? data.weightValues : [0];

    new Chart(weightCanvas, {
      type: "line",
      data: {
        labels,
        datasets: [
          {
            label: "Weight (kg)",
            data: values,
            borderColor: primaryGreen,
            backgroundColor: softSage,
            tension: 0.3,
            fill: true,
            pointRadius: 4,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  // 3. Today's Macro Breakdown Doughnut
  const macroCanvas = document.getElementById("macroChart");
  if (macroCanvas) {
    const totalMacros = data.macroValues.reduce((sum, val) => sum + val, 0);
    new Chart(macroCanvas, {
      type: "doughnut",
      data: {
        labels: ["Protein (g)", "Carbs (g)", "Fats (g)"],
        datasets: [
          {
            data: totalMacros > 0 ? data.macroValues : [1, 1, 1],
            backgroundColor: [primaryGreen, secondaryGreen, "#B3CBB8"],
            borderWidth: 1,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
      },
    });
  }
}

function initAdminFoodEditor() {
  const modal = document.getElementById("editFoodModal");
  const form = document.getElementById("editFoodForm");
  const closeBtn = document.getElementById("closeEditModal");
  if (!modal || !form || !closeBtn) return;

  const setVal = (id, value) => {
    const el = document.getElementById(id);
    if (el) el.value = value ?? "";
  };

  document.querySelectorAll("[data-edit-food]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const food = JSON.parse(btn.dataset.editFood);
      form.action = `/admin/foods/${food.id}/edit`;
      setVal("editName", food.name);
      setVal("editMealType", food.meal_type);
      setVal("editDietaryType", food.dietary_type);
      setVal("editCalories", food.calories);
      setVal("editProtein", food.protein_g);
      setVal("editCarbs", food.carbs_g);
      setVal("editFats", food.fats_g);
      setVal("editFiber", food.fiber_g);
      setVal("editAllergens", food.allergens);
      setVal("editIngredients", food.ingredients);
      setVal("editGoalTags", food.goal_tags);
      setVal("editDescription", food.description);
      modal.hidden = false;
    });
  });

  closeBtn.addEventListener("click", () => {
    modal.hidden = true;
  });

  modal.addEventListener("click", (event) => {
    if (event.target === modal) modal.hidden = true;
  });
}
