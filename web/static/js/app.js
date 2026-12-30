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
    theme.setAttribute("aria-pressed", String(isDark()));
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
  // UXC-30 (D-126): approve and request-changes buttons ask first; a cancelled click sends nothing.
  // One listener on the page, so forms that arrive later (chat messages, CRM months) ask too.
  document.addEventListener("click", function (event) {
    const button = event.target.closest("button[data-confirm]");
    // A required field left empty is shown by the browser first, instead of asking and then refusing.
    if (button && button.form && !button.formNoValidate && !button.form.checkValidity()) return;
    if (button && !window.confirm(button.dataset.confirm)) event.preventDefault();
  });
  document.addEventListener("submit", function (event) {
    const form = event.target.closest("form[data-confirm]");
    if (form && !event.defaultPrevented && !window.confirm(form.dataset.confirm)) event.preventDefault();
  });
  // Turning a switch off asks first (CLI-005: archiving a client). The text and the switch come from the form.
  document.querySelectorAll("form[data-confirm-off]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const toggle = form.elements[form.dataset.confirmOff];
      if (toggle && !toggle.checked && !window.confirm(form.dataset.confirmOffText)) event.preventDefault();
    });
  });
  // Phone lists: a cell with nothing in it takes no line in the card (D-164).
  document.querySelectorAll(".data-table td").forEach(function (cell) {
    if (!cell.textContent.trim() && !cell.querySelector("input, img, svg")) cell.classList.add("is-empty");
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

/* Post form (PRO-047, PRO-056, D-170): each chosen network shows its own formats, with "Select all" for that
   network. A network with only one format has it ticked. A chosen network without a format stops the save, and
   "Next" on a phone, with the message inside that network. The server checks everything again. */
(function () {
  document.querySelectorAll("[data-network-formats]").forEach(function (box) {
    const form = box.closest("form");
    if (!form) return;
    const empty = box.querySelector("[data-formats-empty]");
    const groups = Array.from(box.querySelectorAll("[data-network]"));
    // PRO-061: only the accounts of the chosen client. The only account of a network is ticked by itself.
    function syncAccounts(group, chosen) {
      const client = form.elements.client ? form.elements.client.value : null;
      const labels = Array.from(group.querySelectorAll("[data-accounts] [data-client]"));
      const mine = labels.filter(function (label) { return client === null || label.dataset.client === client; });
      labels.forEach(function (label) {
        const other = mine.indexOf(label) === -1;
        label.hidden = other;
        label.querySelector("input").disabled = other;
      });
      const block = group.querySelector("[data-accounts]");
      if (block) block.hidden = mine.length === 0;
      group.querySelector("[data-no-accounts]").hidden = mine.length > 0 || client === "";
      if (chosen && client && mine.length === 1) mine[0].querySelector("input").checked = true;
    }
    function sync() {
      let shown = 0;
      groups.forEach(function (group) {
        const chosen = form.querySelector('input[name="networks"][value="' + group.dataset.network + '"]').checked;
        const formats = Array.from(group.querySelectorAll('input[name="formats"]'));
        group.hidden = !chosen;
        group.disabled = !chosen;
        syncAccounts(group, chosen);
        if (chosen) shown += 1;
        if (chosen && formats.length === 1) formats[0].checked = true;
        const missing = group.querySelector("[data-format-missing]");
        const without = chosen && !formats.some(function (input) { return input.checked; });
        formats[0].setCustomValidity(without ? missing.textContent : "");
        if (!without) missing.hidden = true;
        const all = group.querySelector("[data-select-formats]");
        if (!all) return;
        const full = formats.every(function (input) { return input.checked; });
        all.hidden = false;
        all.textContent = full ? all.dataset.none : all.dataset.all;
      });
      if (empty) empty.hidden = shown > 0;
    }
    box.addEventListener("click", function (event) {
      const all = event.target.closest("[data-select-formats]");
      if (!all) return;
      const formats = Array.from(all.closest("[data-network]").querySelectorAll('input[name="formats"]'));
      const full = formats.every(function (input) { return input.checked; });
      formats.forEach(function (input) { input.checked = !full; });
      sync();
    });
    // Only after the person tried to go on: the message stays in the network until a format is chosen.
    box.addEventListener("invalid", function (event) {
      if (event.target.name !== "formats") return;
      event.target.closest("[data-network]").querySelector("[data-format-missing]").hidden = false;
    }, true);
    form.addEventListener("change", sync);
    sync();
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
    // UXC-06: with approval without login on, one approval decides, so "Who must approve" is hidden.
    // UXC-07: the link's validity days show only while "Approval link expires" is on.
    const withoutLogin = form.querySelector('[name="approval_without_login"]');
    const expires = form.querySelector('[name="link_expires"]');
    const validDays = form.querySelector('[name="link_valid_days"]');
    const validDaysRow = validDays ? validDays.closest("p") : null;
    function sync() {
      const chosen = form.querySelector('[name="approval_mode"]:checked');
      const oneApprovalOnly = withoutLogin && withoutLogin.checked;
      modeRow.hidden = !required.checked || oneApprovalOnly;
      minimumRow.hidden = !required.checked || oneApprovalOnly || !chosen || chosen.value !== "minimum";
      if (validDaysRow && expires) validDaysRow.hidden = !expires.checked;
    }
    form.addEventListener("change", sync);
    sync();
  });
})();

/* Multi-country picker (Igor, 2026-12-28): a search box above a scrollable list of checkboxes, in place of a long
   multiple select. The select stays in the form (hidden); each checkbox sets its option, so the values submitted
   are the select's own. Labels come from data attributes so they stay translatable. */
(function () {
  document.querySelectorAll("select[data-country-multi]").forEach(function (select) {
    if (select.dataset.multiReady) return;
    select.dataset.multiReady = "1";
    const wrapper = document.createElement("div");
    wrapper.className = "multi-picker";
    const search = document.createElement("input");
    search.type = "search";
    search.className = "multi-picker-search";
    search.placeholder = select.dataset.multiPlaceholder || "";
    search.setAttribute("aria-label", select.dataset.multiPlaceholder || "");
    const list = document.createElement("ul");
    list.className = "multi-picker-list";
    const rows = Array.from(select.options).map(function (option) {
      const item = document.createElement("li");
      const label = document.createElement("label");
      const box = document.createElement("input");
      box.type = "checkbox";
      box.checked = option.selected;
      box.addEventListener("change", function () {
        option.selected = box.checked;
      });
      label.appendChild(box);
      label.appendChild(document.createTextNode(" " + option.textContent));
      item.appendChild(label);
      list.appendChild(item);
      return { item: item, text: option.textContent.toLowerCase(), box: box, option: option };
    });
    search.addEventListener("input", function () {
      const needle = search.value.trim().toLowerCase();
      rows.forEach(function (row) {
        row.item.hidden = needle !== "" && row.text.indexOf(needle) === -1;
      });
    });
    wrapper.appendChild(search);
    wrapper.appendChild(list);
    select.parentNode.insertBefore(wrapper, select);
    select.hidden = true;
    select.setAttribute("aria-hidden", "true");
    select.tabIndex = -1;
  });
})();

/* Loading state of every form that changes something (SCR-001): the button shows it is sending and a second
   tap sends nothing, so a slow connection never saves the same thing twice. It listens on the window, after the page's
   own handlers, so a form they cancelled (a "no" to a question, a drag, a check) is left alone. */
(function () {
  const RELEASE_AFTER_MS = 20000; // the request was stopped or never answered: let the person try again
  const status = document.getElementById("sending-status");

  function release(form) {
    form.removeAttribute("aria-busy");
    form.querySelectorAll(".is-sending").forEach(function (button) { button.classList.remove("is-sending"); });
    if (status) status.textContent = "";
  }

  window.addEventListener("submit", function (event) {
    const form = event.target;
    // A download stays on the same page, so there would be nothing to end its loading state.
    if (event.defaultPrevented || form.method !== "post" || form.hasAttribute("data-download")) return;
    if (form.getAttribute("aria-busy") === "true") { event.preventDefault(); return; }
    form.setAttribute("aria-busy", "true");
    // The button is not disabled: a disabled button's name and value would not be sent.
    if (event.submitter) event.submitter.classList.add("is-sending");
    if (status) status.textContent = status.dataset.sending;
    window.setTimeout(function () { release(form); }, RELEASE_AFTER_MS);
  });
  // Back to a page kept by the browser: its forms work again.
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) document.querySelectorAll("form[aria-busy]").forEach(release);
  });
})();

/* The briefing asks some questions only after a given answer (ONB-020). The server decides again when it saves;
   without JavaScript every question is on the page. */
(function () {
  const form = document.querySelector("[data-briefing]");
  if (!form) return;
  function given(key) {
    return Array.from(form.querySelectorAll('[name="' + key + '"]:checked')).map(function (input) { return input.value; });
  }
  function refresh() {
    form.querySelectorAll("[data-needs]").forEach(function (question) {
      const opening = question.dataset.opensWith.split(" ");
      question.hidden = !given(question.dataset.needs).some(function (value) { return opening.includes(value); });
    });
  }
  form.addEventListener("change", refresh);
  refresh();
})();
