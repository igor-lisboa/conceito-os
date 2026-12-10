/* Shared controls; content remains accessible without JavaScript. */
(function () {
  const root = document.documentElement;
  const theme = document.getElementById("theme-toggle");
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  function isDark() {
    const forced = root.getAttribute("data-theme");
    return forced ? forced === "dark" : system.matches;
  }
  function showTheme() {
    const dark = isDark();
    theme.setAttribute("aria-pressed", String(dark));
    theme.setAttribute("aria-label", dark ? theme.dataset.lightLabel : theme.dataset.darkLabel);
    theme.title = theme.getAttribute("aria-label");
  }
  theme.addEventListener("click", function () {
    const next = isDark() ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("conceito-theme", next); } catch (e) {}
    showTheme();
  });
  system.addEventListener("change", showTheme);
  window.addEventListener("storage", function (event) {
    if (event.key !== "conceito-theme") return;
    if (event.newValue === "dark" || event.newValue === "light") root.setAttribute("data-theme", event.newValue);
    else root.removeAttribute("data-theme");
    showTheme();
  });
  showTheme();
  document.querySelectorAll("[data-language-select]").forEach(function (select) {
    select.addEventListener("change", function () { select.form.submit(); });
  });
  const sidebar = document.getElementById("workspace-menu");
  const overlay = document.querySelector(".menu-overlay");
  const toggles = document.querySelectorAll("[data-menu-toggle]");
  let opener;
  function setMenu(open) {
    if (!sidebar) return;
    document.body.classList.toggle("menu-open", open);
    overlay.hidden = !open;
    toggles.forEach(function (button) { button.setAttribute("aria-expanded", String(open)); });
    if (open) sidebar.querySelector("a, button").focus();
    else if (opener) opener.focus();
  }
  toggles.forEach(function (button) {
    button.addEventListener("click", function () {
      opener = button;
      setMenu(!document.body.classList.contains("menu-open"));
    });
  });
  document.querySelectorAll("[data-menu-close]").forEach(function (button) {
    button.addEventListener("click", function () { setMenu(false); });
  });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
      if (document.body.classList.contains("menu-open")) setMenu(false);
      document.querySelectorAll(".dropdown[open]").forEach(function (menu) {
        menu.open = false;
        menu.querySelector("summary").focus();
      });
    }
    if (event.key === "Tab" && document.body.classList.contains("menu-open")) {
      const elements = sidebar.querySelectorAll("a[href], button");
      const first = elements[0], last = elements[elements.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
  });
  document.addEventListener("click", function (event) {
    document.querySelectorAll(".dropdown[open]").forEach(function (menu) {
      if (!menu.contains(event.target)) menu.open = false;
    });
  });
  window.matchMedia("(min-width: 1024px)").addEventListener("change", function (event) {
    if (event.matches && document.body.classList.contains("menu-open")) setMenu(false);
  });
  // Desktop: the sidebar can be hidden to give the work area the full width. The choice is remembered.
  const sidebarToggle = document.querySelector("[data-sidebar-toggle]");
  function setSidebarCollapsed(collapsed) {
    root.classList.toggle("sidebar-collapsed", collapsed);
    try { localStorage.setItem("conceito-sidebar", collapsed ? "collapsed" : "open"); } catch (e) {}
    if (!sidebarToggle) return;
    sidebarToggle.setAttribute("aria-expanded", String(!collapsed));
    sidebarToggle.setAttribute("aria-label", collapsed ? sidebarToggle.dataset.showLabel : sidebarToggle.dataset.hideLabel);
    sidebarToggle.title = sidebarToggle.getAttribute("aria-label");
  }
  if (sidebarToggle) {
    setSidebarCollapsed(root.classList.contains("sidebar-collapsed"));
    sidebarToggle.addEventListener("click", function () {
      setSidebarCollapsed(!root.classList.contains("sidebar-collapsed"));
    });
  }
  // Changes that remove a client approval, or undo a publication, ask first (PRO-024, PRO-025).
  // The server still refuses them without the confirmation; this only asks the person before sending.
  document.querySelectorAll("form[data-confirm-approval]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.dataset.confirmApproval)) { event.preventDefault(); return; }
      const flag = form.querySelector("input[name=confirmed]");
      if (flag) flag.value = "1";
    });
  });
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });
  // Account page: ask for the current password only once the email is being changed.
  // The server still checks it (AUTH-025); without this script the field is shown after a failed save.
  document.querySelectorAll("form[data-email-gate]").forEach(function (form) {
    const email = form.querySelector("input[name=email]");
    const gated = form.querySelector("[data-gated-field]");
    if (!email || !gated) return;
    const original = (form.dataset.originalEmail || "").trim().toLowerCase();
    email.addEventListener("input", function () {
      const value = email.value.trim().toLowerCase();
      gated.hidden = value === "" || value === original;
    });
  });
})();

/* Client form (CLI-010): the "who must approve" rows show only when approval is required,
   and the number only when "a set number" is chosen. The server ignores hidden values anyway. */
(function () {
  document.querySelectorAll("form[data-approval-rule]").forEach(function (form) {
    const required = form.querySelector('[name="client_approval_required"]');
    const modeInputs = form.querySelectorAll('[name="approval_mode"]');
    const minimum = form.querySelector('[name="approval_minimum"]');
    if (!required || !modeInputs.length || !minimum) return;
    const modeRow = form.querySelector("[data-approval-rule-fields]");
    const minimumRow = minimum.closest(".form-field");
    if (!modeRow || !minimumRow) return;
    function sync() {
      const chosen = form.querySelector('[name="approval_mode"]:checked');
      modeRow.hidden = !required.checked;
      minimumRow.hidden = !required.checked || !chosen || chosen.value !== "minimum";
    }
    form.addEventListener("change", sync);
    sync();
  });
})();
