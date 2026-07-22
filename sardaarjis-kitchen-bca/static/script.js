/**
 * script.js — small, dependency-free UI helpers.
 *
 * Handles the "Home" and "Menu" dropdowns in the top nav. (The homepage
 * hero's "Explore Our Menu" button is a plain anchor link straight to the
 * "Our Specialties" section, not a dropdown.) Every trigger button
 * has a data-dropdown attribute pointing at the id of the panel it opens;
 * clicking a trigger toggles its panel and closes any other open one,
 * and clicking anywhere else on the page closes whatever is open.
 *
 * Also handles the dark/light theme toggle in the Home dropdown: it flips
 * a data-theme="dark" attribute on <html> and remembers the choice in
 * localStorage (read back by an inline script in base.html's <head> so
 * the right theme applies before first paint).
 */
document.addEventListener("DOMContentLoaded", function () {
  const triggers = document.querySelectorAll("[data-dropdown]");

  function closeAll(except) {
    triggers.forEach(function (btn) {
      const panel = document.getElementById(btn.getAttribute("data-dropdown"));
      if (panel && panel !== except) {
        panel.classList.remove("open");
        btn.setAttribute("aria-expanded", "false");
      }
    });
  }

  triggers.forEach(function (btn) {
    const panel = document.getElementById(btn.getAttribute("data-dropdown"));
    if (!panel) return;
    btn.setAttribute("aria-expanded", "false");
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      const isOpen = panel.classList.contains("open");
      closeAll(null);
      if (!isOpen) {
        panel.classList.add("open");
        btn.setAttribute("aria-expanded", "true");
      }
    });
  });

  document.addEventListener("click", function () {
    closeAll(null);
  });

  // ---- Dark / light theme toggle ----
  const root = document.documentElement;
  const themeBtn = document.getElementById("theme-toggle");
  const themeIcon = document.getElementById("theme-toggle-icon");
  const themeLabel = document.getElementById("theme-toggle-label");

  function isDark() {
    return root.getAttribute("data-theme") === "dark";
  }

  function syncThemeButton() {
    if (!themeIcon || !themeLabel) return;
    if (isDark()) {
      themeIcon.innerHTML = "&#9728;&#65039;";
      themeLabel.textContent = "Light Mode";
    } else {
      themeIcon.innerHTML = "&#127769;";
      themeLabel.textContent = "Dark Mode";
    }
  }

  syncThemeButton();

  if (themeBtn) {
    themeBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      if (isDark()) {
        root.removeAttribute("data-theme");
        localStorage.setItem("kjk-theme", "light");
      } else {
        root.setAttribute("data-theme", "dark");
        localStorage.setItem("kjk-theme", "dark");
      }
      syncThemeButton();
    });
  }
});

/**
 * Checkout page — toggles the UPI QR panel depending on which payment
 * method radio ("UPI" or "COD") the customer has selected.
 */
document.addEventListener("DOMContentLoaded", function () {
  var paymentRadios = document.querySelectorAll('input[name="payment_method"]');
  var upiPanel = document.getElementById("upi-payment-panel");
  if (!paymentRadios.length || !upiPanel) return;

  function syncPanel() {
    var selected = document.querySelector('input[name="payment_method"]:checked');
    var isUpi = selected && selected.value === "UPI";
    upiPanel.classList.toggle("is-hidden", !isUpi);
  }

  paymentRadios.forEach(function (radio) {
    radio.addEventListener("change", syncPanel);
  });
  syncPanel();
});
