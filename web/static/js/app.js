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
  // UXC-30 (D-126): approve and request-changes buttons ask first; a cancelled click sends nothing.
  document.querySelectorAll("button[data-confirm]").forEach(function (button) {
    button.addEventListener("click", function (event) {
      if (!window.confirm(button.dataset.confirm)) event.preventDefault();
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

/* Post form (PRO-056): show only the formats that every selected network allows. The server checks it too. */
(function () {
  document.querySelectorAll('input[name="content_format"][data-formats-by-network]').forEach(function (radio) {
    const form = radio.form;
    if (!form) return;
    const allowedByNetwork = JSON.parse(radio.dataset.formatsByNetwork);
    const formats = form.querySelectorAll('input[name="content_format"]');
    function sync() {
      const networks = Array.from(form.querySelectorAll('input[name="networks"]:checked')).map(function (box) {
        return box.value;
      });
      let allowed = null;
      networks.forEach(function (network) {
        const formatsOfNetwork = allowedByNetwork[network] || [];
        allowed = allowed === null ? formatsOfNetwork.slice() : allowed.filter(function (f) {
          return formatsOfNetwork.indexOf(f) !== -1;
        });
      });
      formats.forEach(function (input) {
        const shown = allowed === null || allowed.indexOf(input.value) !== -1;
        const row = input.closest("label") || input.parentElement;
        row.hidden = !shown;
        if (!shown) input.checked = false;
      });
      const none = form.querySelector('[data-no-common-format]');
      if (none) none.hidden = !(allowed !== null && allowed.length === 0);
      const checked = form.querySelector('input[name="content_format"]:checked');
      if (!checked && allowed && allowed.length) {
        const first = Array.from(formats).find(function (input) { return allowed.indexOf(input.value) !== -1; });
        if (first) first.checked = true;
      }
    }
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

/* Country picker (UXC-02; Igor, 2026-12-23): a searchable list in place of the phone country select.
   The select stays in the form (hidden) and is what is submitted and read by the phone mask.
   Keys: type to filter, arrows to move, Enter to choose, Escape to close. Follows the ARIA combobox pattern. */
(function () {
  document.querySelectorAll("select[data-country-picker]").forEach(function (select) {
    if (select.dataset.pickerReady) return;
    select.dataset.pickerReady = "1";
    const options = Array.from(select.options);
    const wrapper = document.createElement("div");
    wrapper.className = "country-picker";
    const input = document.createElement("input");
    input.type = "text";
    input.className = "country-picker-input";
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-label", select.getAttribute("aria-label") || "");
    input.autocomplete = "off";
    const list = document.createElement("ul");
    list.className = "country-picker-list";
    list.setAttribute("role", "listbox");
    list.id = (select.id || "country") + "-picker-list";
    list.hidden = true;
    input.setAttribute("aria-controls", list.id);
    wrapper.appendChild(input);
    wrapper.appendChild(list);
    select.parentNode.insertBefore(wrapper, select);
    select.hidden = true;
    select.setAttribute("aria-hidden", "true");
    select.tabIndex = -1;

    const items = options.map(function (option, index) {
      const item = document.createElement("li");
      item.setAttribute("role", "option");
      item.id = list.id + "-" + index;
      item.dataset.value = option.value;
      item.dataset.search = (option.dataset.search || option.textContent).toLowerCase();
      item.textContent = option.textContent;
      list.appendChild(item);
      return item;
    });
    const empty = document.createElement("li");
    empty.className = "country-picker-empty";
    empty.hidden = true;
    empty.textContent = select.dataset.countryNoResults || "";
    list.appendChild(empty);

    let active = null;
    function selectedOption() {
      return options.find(function (option) { return option.value === select.value; }) || options[0];
    }
    function showSelected() {
      input.value = selectedOption() ? selectedOption().textContent : "";
      items.forEach(function (item) {
        item.setAttribute("aria-selected", String(item.dataset.value === select.value));
      });
    }
    // A value set by a script (for example the time zone hint) shows in the box too.
    select.addEventListener("change", showSelected);
    function visibleItems() {
      return items.filter(function (item) { return !item.hidden; });
    }
    function setActive(item) {
      if (active) active.classList.remove("is-active");
      active = item;
      if (item) {
        item.classList.add("is-active");
        input.setAttribute("aria-activedescendant", item.id);
        item.scrollIntoView({ block: "nearest" });
      } else {
        input.removeAttribute("aria-activedescendant");
      }
    }
    function open() {
      list.hidden = false;
      input.setAttribute("aria-expanded", "true");
    }
    function close() {
      list.hidden = true;
      input.setAttribute("aria-expanded", "false");
      setActive(null);
    }
    function choose(item) {
      if (!item) return;
      select.value = item.dataset.value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      showSelected();
      close();
    }
    function filter() {
      const terms = input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
      items.forEach(function (item) {
        item.hidden = !terms.every(function (term) { return item.dataset.search.indexOf(term) !== -1; });
      });
      empty.hidden = visibleItems().length > 0;
      setActive(visibleItems()[0] || null);
    }

    input.addEventListener("focus", function () {
      input.select();
      filter();
      open();
    });
    input.addEventListener("input", function () {
      filter();
      open();
    });
    input.addEventListener("keydown", function (event) {
      const shown = visibleItems();
      const index = shown.indexOf(active);
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        open();
        if (!shown.length) return;
        const step = event.key === "ArrowDown" ? 1 : -1;
        setActive(shown[(index + step + shown.length) % shown.length]);
      } else if (event.key === "Enter") {
        if (!list.hidden && active) {
          event.preventDefault();
          choose(active);
        }
      } else if (event.key === "Escape") {
        if (!list.hidden) {
          event.preventDefault();
          close();
          showSelected();
        }
      } else if (event.key === "Tab") {
        close();
        showSelected();
      }
    });
    list.addEventListener("mousedown", function (event) {
      // Keep focus in the input while a choice is picked with the mouse or a touch.
      event.preventDefault();
    });
    list.addEventListener("click", function (event) {
      const item = event.target.closest("li[role=option]");
      if (item && !item.hidden) {
        choose(item);
        input.focus();
      }
    });
    input.addEventListener("blur", function () {
      close();
      showSelected();
    });
    showSelected();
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
