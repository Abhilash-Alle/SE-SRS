/**
 * NutriPlan AI — Main Frontend Script (Vanilla JavaScript)
 *
 * Beginner-friendly structure designed for easy explanation and future
 * integration with a Python Flask + SQLite backend.
 */

document.addEventListener("DOMContentLoaded", () => {
  initNavbarScroll();
  initMobileMenu();
  initActiveNavTracking();
  initMealCategoryFilter();
  initWaterPreviewControl();
  initScrollReveal();
  initPreviewModal();
  syncHomepageAuthState();
  updateFooterYear();
});

/* --------------------------------------------------------------------------
   1. Sticky Navbar Shadow on Scroll
   -------------------------------------------------------------------------- */
function initNavbarScroll() {
  const navbar = document.getElementById("navbar");
  if (!navbar) return;

  const toggleScrolledClass = () => {
    if (window.scrollY > 12) {
      navbar.classList.add("scrolled");
    } else {
      navbar.classList.remove("scrolled");
    }
  };

  toggleScrolledClass();
  window.addEventListener("scroll", toggleScrolledClass, { passive: true });
}

/* --------------------------------------------------------------------------
   2. Responsive Mobile Navigation Drawer
   -------------------------------------------------------------------------- */
function initMobileMenu() {
  const toggleBtn = document.getElementById("mobileMenuToggle");
  const mobileMenu = document.getElementById("mobileMenu");
  if (!toggleBtn || !mobileMenu) return;

  const closeMenu = () => {
    toggleBtn.setAttribute("aria-expanded", "false");
    mobileMenu.hidden = true;
  };

  toggleBtn.addEventListener("click", () => {
    const isExpanded = toggleBtn.getAttribute("aria-expanded") === "true";
    toggleBtn.setAttribute("aria-expanded", String(!isExpanded));
    mobileMenu.hidden = isExpanded;
  });

  // Close drawer when any mobile link or button is clicked
  mobileMenu.querySelectorAll("a, button").forEach((element) => {
    element.addEventListener("click", closeMenu);
  });

  // Close drawer on Escape key
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !mobileMenu.hidden) {
      closeMenu();
    }
  });
}

/* --------------------------------------------------------------------------
   3. Highlight Active Section in Navbar
   -------------------------------------------------------------------------- */
function initActiveNavTracking() {
  const navLinks = document.querySelectorAll(".nav-links .nav-link");
  const sections = document.querySelectorAll("main section[id]");
  if (!navLinks.length || !sections.length) return;

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        const activeId = entry.target.getAttribute("id");
        navLinks.forEach((link) => {
          const matches = link.getAttribute("href") === `#${activeId}`;
          link.classList.toggle("active", matches);
        });
      });
    },
    {
      rootMargin: "-40% 0px -50% 0px",
      threshold: 0,
    }
  );

  sections.forEach((section) => observer.observe(section));
}

/* --------------------------------------------------------------------------
   4. Featured Meals Category Filter (All / Breakfast / Lunch / Dinner)
   -------------------------------------------------------------------------- */
function initMealCategoryFilter() {
  const filterButtons = document.querySelectorAll(".filter-pill");
  const mealCards = document.querySelectorAll("#mealsGrid .meal-card");
  if (!filterButtons.length || !mealCards.length) return;

  filterButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const selectedCategory = button.dataset.filter;

      // Update active button state
      filterButtons.forEach((btn) => btn.classList.remove("active"));
      button.classList.add("active");

      // Show matching meal cards
      mealCards.forEach((card) => {
        const cardCategory = card.dataset.category;
        const shouldShow =
          selectedCategory === "all" || cardCategory === selectedCategory;
        card.classList.toggle("is-hidden", !shouldShow);
      });
    });
  });
}

/* --------------------------------------------------------------------------
   5. Dashboard Preview — Sample Water Intake Widget
   -------------------------------------------------------------------------- */
function initWaterPreviewControl() {
  const glassesContainer = document.getElementById("waterGlasses");
  const label = document.getElementById("waterCounterLabel");
  const hintText = document.getElementById("waterHintText");
  const decreaseBtn = document.getElementById("waterDecrease");
  const increaseBtn = document.getElementById("waterIncrease");

  if (!glassesContainer || !label || !decreaseBtn || !increaseBtn) return;

  const glasses = glassesContainer.querySelectorAll(".glass");
  const maxGlasses = glasses.length;
  let currentCount = 6;

  const renderWaterState = () => {
    glasses.forEach((glass, index) => {
      glass.classList.toggle("filled", index < currentCount);
    });
    label.textContent = `${currentCount} / ${maxGlasses} glasses`;

    if (hintText) {
      const liters = (currentCount * 0.25).toFixed(2).replace(/\.?0+$/, "");
      const formattedLiters = liters.includes(".") ? liters : `${liters}.0`;
      hintText.textContent = `Interactive UI preview — ${formattedLiters}L of 2.0L daily target`;
    }
  };

  decreaseBtn.addEventListener("click", () => {
    if (currentCount > 0) {
      currentCount -= 1;
      renderWaterState();
    }
  });

  increaseBtn.addEventListener("click", () => {
    if (currentCount < maxGlasses) {
      currentCount += 1;
      renderWaterState();
    }
  });
}

/* --------------------------------------------------------------------------
   6. Subtle Scroll Reveal Animation
   -------------------------------------------------------------------------- */
function initScrollReveal() {
  const revealItems = document.querySelectorAll(".reveal");
  if (!revealItems.length) return;

  if (!("IntersectionObserver" in window)) {
    revealItems.forEach((item) => item.classList.add("is-visible"));
    return;
  }

  const revealObserver = new IntersectionObserver(
    (entries, observer) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    {
      threshold: 0.12,
      rootMargin: "0px 0px -30px 0px",
    }
  );

  revealItems.forEach((item) => revealObserver.observe(item));
}

/* --------------------------------------------------------------------------
   7. Accessible Info Modal for Upcoming Backend Features (No alert() boxes)
   -------------------------------------------------------------------------- */
function initPreviewModal() {
  const modal = document.getElementById("infoModal");
  const modalBadge = document.getElementById("modalBadge");
  const modalTitle = document.getElementById("modalTitle");
  const modalBody = document.getElementById("modalBody");
  const modalDetails = document.getElementById("modalDetails");
  const closeBtn = document.getElementById("modalCloseBtn");
  const primaryAction = document.getElementById("modalPrimaryAction");
  const secondaryAction = document.getElementById("modalSecondaryAction");

  if (!modal) return;

  const modalContentMap = {
    login: {
      badge: "Phase 2 · Authentication",
      title: "User Login — Coming Soon",
      body: "Account authentication and user profiles will be connected to the Python Flask backend and SQLite database in the next development phase.",
      bullets: [
        "Secure user registration and login endpoints",
        "Saved personal health profile and dietary preferences",
        "Access to meal history, weight logs, and feedback",
      ],
    },
    "get-started": {
      badge: "Phase 2 · Meal Planner",
      title: "Personalized Plan Builder — Coming Soon",
      body: "The interactive plan generator will collect your profile details and connect to the Scikit-learn recommendation engine once the Flask backend is built.",
      bullets: [
        "Inputs: Age, Gender, Height, Weight, Activity Level, and Goal",
        "Preferences: Dietary type, allergies, and disliked foods",
        "Outputs: BMI/BMR/TDEE targets and daily/weekly meal plans",
      ],
    },
    contact: {
      badge: "Project Information",
      title: "Contact NutriPlan AI",
      body: "NutriPlan AI is an academic software engineering & machine learning project built with clean HTML5, CSS3, Vanilla JS, and an upcoming Python Flask backend.",
      bullets: [
        "Frontend stack: Semantic HTML5, CSS3, Vanilla JavaScript",
        "Planned backend: Python, Flask, SQLite, Pandas, NumPy, Scikit-learn",
      ],
    },
    privacy: {
      badge: "Prototype Policy",
      title: "Privacy Policy (Preview)",
      body: "This frontend homepage currently displays static UI and illustrative sample data only. No personal data is collected, stored, or transmitted.",
      bullets: [
        "Zero tracking cookies or third-party analytics in this prototype",
        "Backend data storage rules will be finalized with Flask + SQLite",
      ],
    },
    terms: {
      badge: "Prototype Notice",
      title: "Terms of Service (Preview)",
      body: "NutriPlan AI is presented for educational demonstration purposes. Displayed meal nutrition values are sample figures, not medical or clinical advice.",
      bullets: [
        "Consult a qualified healthcare professional for medical nutrition needs",
        "Sample figures are illustrative placeholders for the UI preview",
      ],
    },
  };

  let lastFocusedElement = null;

  const openModal = (key) => {
    const content = modalContentMap[key] || modalContentMap["get-started"];
    lastFocusedElement = document.activeElement;

    modalBadge.textContent = content.badge;
    modalTitle.textContent = content.title;
    modalBody.textContent = content.body;

    const listItems = content.bullets.map((item) => `<li>${item}</li>`).join("");
    modalDetails.innerHTML = `<ul>${listItems}</ul>`;

    modal.hidden = false;
    document.body.style.overflow = "hidden";
    closeBtn.focus();
  };

  const closeModal = () => {
    modal.hidden = true;
    document.body.style.overflow = "";
    if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
      lastFocusedElement.focus();
    }
  };

  document.querySelectorAll("[data-modal-trigger]").forEach((trigger) => {
    trigger.addEventListener("click", () => {
      openModal(trigger.dataset.modalTrigger);
    });
  });

  closeBtn.addEventListener("click", closeModal);
  primaryAction.addEventListener("click", closeModal);
  secondaryAction.addEventListener("click", closeModal);

  modal.addEventListener("click", (event) => {
    if (event.target === modal) {
      closeModal();
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !modal.hidden) {
      closeModal();
    }
  });
}

/* --------------------------------------------------------------------------
   8. Sync Homepage Auth Buttons with Flask Session (/api/auth/me)
   -------------------------------------------------------------------------- */
async function syncHomepageAuthState() {
  const navAuth = document.getElementById("navAuthActions");
  const mobileAuth = document.getElementById("mobileAuthActions");
  if (!navAuth) return;

  try {
    const response = await fetch("/api/auth/me", { credentials: "same-origin" });
    if (!response.ok) return;
    const data = await response.json();
    if (!data.authenticated || !data.user) return;

    const targetHref = data.user.role === "admin" ? "/admin" : "/dashboard";
    const targetLabel = data.user.role === "admin" ? "Admin Panel" : "Dashboard";

    navAuth.innerHTML = `
      <a href="${targetHref}" class="btn btn-primary">${targetLabel}</a>
      <a href="/logout" class="btn btn-ghost">Logout</a>
    `;

    if (mobileAuth) {
      mobileAuth.innerHTML = `
        <a href="${targetHref}" class="btn btn-primary btn-full">${targetLabel}</a>
        <a href="/logout" class="btn btn-outline btn-full">Logout</a>
      `;
    }

    document.querySelectorAll("[data-plan-cta]").forEach((cta) => {
      cta.setAttribute("href", "/meal-plan");
    });
  } catch (_err) {
    // Gracefully stay static if opened directly without Flask server
  }
}

/* --------------------------------------------------------------------------
   9. Dynamic Footer Year
   -------------------------------------------------------------------------- */
function updateFooterYear() {
  const yearEl = document.getElementById("currentYear");
  if (yearEl) {
    yearEl.textContent = String(new Date().getFullYear());
  }
}
