/* Searchable picker in place of a long select: the phone country code, the country of a company and the time zone
   (UXC-02, AUTH-047, D-184). The select stays in the form (hidden) and is what is submitted.
   A button shows the choice. It opens a panel with a search box and the whole list, opened at the current choice.
   Keys: type to filter, arrows to move, Enter to choose, Escape to close (ARIA combobox with a listbox).

   What an option can carry (all optional):
   data-label  main text        data-note   second line or right side     data-short  text of the closed button
   data-group  heading          data-search text the search looks at      data-alias  old name: listed only if chosen
   What the select can carry: data-picker-search (placeholder), data-country-no-results, data-picker-clock (shows the
   time now in each zone), data-device-label (offers the browser's own zone first). */
(function () {
  "use strict";

  // "São Paulo" is found by "sao paulo".
  function plain(text) {
    return String(text || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  function make(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text) { node.textContent = text; }
    return node;
  }

  function timeIn(zone) {
    try {
      return new Intl.DateTimeFormat(document.documentElement.lang || undefined, { hour: "2-digit", minute: "2-digit", timeZone: zone }).format(new Date());
    } catch (error) {
      return "";
    }
  }

  function browserZone() {
    try { return Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (error) { return ""; }
  }

  function build(select, number) {
    var name = select.getAttribute("aria-label") || "";
    var base = select.id || "picker-" + number;
    var clock = select.hasAttribute("data-picker-clock");
    var options = Array.from(select.options);
    if (select.hasAttribute("data-picker-sort")) {
      // The first option is the usual one and stays first; the others go in the order of the page's language.
      var order = new Intl.Collator(document.documentElement.lang || undefined);
      var nameOf = function (option) { return (option.dataset.label || option.textContent).replace(/^[^\p{L}]+/u, ""); };
      options = options.slice(0, 1).concat(options.slice(1).sort(function (a, b) { return order.compare(nameOf(a), nameOf(b)); }));
    }
    var rows = null;      // built the first time the panel opens: a time zone list has hundreds of rows
    var active = null;

    var wrapper = make("div", "picker" + (options.some(function (o) { return o.dataset.short; }) ? " picker-compact" : ""));
    var button = make("button", "picker-button");
    button.type = "button";
    button.id = base + "-button";
    button.setAttribute("aria-haspopup", "dialog");
    button.setAttribute("aria-expanded", "false");
    var shown = make("span", "picker-value");
    button.appendChild(shown);
    var panel = make("div", "picker-panel");
    panel.hidden = true;
    var search = make("input", "picker-search");
    search.type = "text";
    search.autocomplete = "off";
    search.spellcheck = false;
    search.placeholder = select.dataset.pickerSearch || "";
    search.setAttribute("role", "combobox");
    search.setAttribute("aria-autocomplete", "list");
    search.setAttribute("aria-expanded", "true");
    search.setAttribute("aria-label", select.dataset.pickerSearch || name);
    var list = make("ul", "picker-list");
    list.id = base + "-list";
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", name);
    search.setAttribute("aria-controls", list.id);
    var empty = make("p", "picker-empty", select.dataset.countryNoResults);
    empty.setAttribute("role", "status");
    empty.hidden = true;
    panel.append(search, list, empty);
    wrapper.append(button, panel);
    select.parentNode.insertBefore(wrapper, select);
    document.querySelectorAll('label[for="' + select.id + '"]').forEach(function (label) { label.htmlFor = button.id; });
    select.hidden = true;
    select.setAttribute("aria-hidden", "true");
    select.tabIndex = -1;

    function chosen() {
      return options.find(function (option) { return option.value === select.value; }) || options[0];
    }
    function noteOf(option) {
      var time = clock && option.value ? timeIn(option.value) : "";
      return [option.dataset.note, time].filter(Boolean).join(" · ");
    }
    function showChosen() {
      var option = chosen();
      if (!option) { return; }
      var label = option.dataset.label || option.textContent;
      shown.textContent = "";
      shown.appendChild(make("span", "picker-label", option.dataset.short || label));
      if (clock) { shown.appendChild(make("small", "", noteOf(option))); }
      button.setAttribute("aria-label", name + ": " + label + (option.dataset.note ? " " + option.dataset.note : ""));
    }

    function addRow(option, group) {
      var item = make("li", "picker-option");
      item.setAttribute("role", "option");
      item.id = list.id + "-" + rows.length;
      item.appendChild(make("span", "picker-label", option.dataset.label || option.textContent));
      item.appendChild(make("small", "", noteOf(option)));
      list.appendChild(item);
      rows.push({ item: item, value: option.value, group: group, text: plain(option.dataset.search || option.textContent) });
    }
    function addGroup(title) {
      var heading = make("li", "picker-group", title);
      heading.setAttribute("role", "presentation");
      list.appendChild(heading);
      return heading;
    }
    function fill() {
      rows = [];
      if (select.hasAttribute("data-device-label")) {
        var device = options.find(function (option) { return option.value === browserZone(); });
        if (device) { addRow(device, addGroup(select.dataset.deviceLabel)); }
      }
      var groups = new Map();
      options.forEach(function (option) {
        if (option.hasAttribute("data-alias") && option.value !== select.value) { return; }
        var title = option.dataset.group || "";
        if (!groups.has(title)) { groups.set(title, []); }
        groups.get(title).push(option);
      });
      groups.forEach(function (members, title) {
        var heading = title ? addGroup(title) : null;
        members.forEach(function (option) { addRow(option, heading); });
      });
    }

    function visible() { return rows.filter(function (row) { return !row.item.hidden; }); }
    function setActive(row, where) {
      if (active) { active.item.classList.remove("is-active"); }
      active = row || null;
      if (!active) { search.removeAttribute("aria-activedescendant"); return; }
      active.item.classList.add("is-active");
      search.setAttribute("aria-activedescendant", active.item.id);
      // Only the list scrolls, never the page.
      var top = active.item.offsetTop;
      if (where === "middle") { list.scrollTop = top - list.clientHeight / 2 + active.item.offsetHeight / 2; }
      else if (top < list.scrollTop) { list.scrollTop = top; }
      else if (top + active.item.offsetHeight > list.scrollTop + list.clientHeight) { list.scrollTop = top + active.item.offsetHeight - list.clientHeight; }
    }
    function filter() {
      var text = plain(search.value.trim());
      var terms = text.split(/\s+/).filter(Boolean);
      var headings = new Set();
      rows.forEach(function (row) {
        row.item.hidden = !terms.every(function (term) { return row.text.indexOf(term) !== -1; });
        if (!row.item.hidden && row.group) { headings.add(row.group); }
      });
      list.querySelectorAll(".picker-group").forEach(function (heading) { heading.hidden = !headings.has(heading); });
      var left = visible();
      empty.hidden = left.length > 0;
      list.hidden = left.length === 0;
      // The best match first: a name that starts with what was typed.
      var best = left.find(function (row) { return row.text.indexOf(text) === 0; });
      setActive(best || left[0], "middle");
    }
    function open() {
      if (!rows) { fill(); }
      search.value = "";
      filter();
      panel.hidden = false;
      button.setAttribute("aria-expanded", "true");
      rows.forEach(function (row) { row.item.setAttribute("aria-selected", String(row.value === select.value)); });
      // Near the right edge of the page the panel lines up with the other side.
      panel.classList.remove("is-end");
      if (panel.getBoundingClientRect().right > document.documentElement.clientWidth - 8) { panel.classList.add("is-end"); }
      var now = rows.slice().reverse().find(function (row) { return row.value === select.value; });
      setActive(now || rows[0], "middle");
      search.focus({ preventScroll: true });
      panel.scrollIntoView({ block: "nearest" });
    }
    function close(back) {
      if (panel.hidden) { return; }
      panel.hidden = true;
      button.setAttribute("aria-expanded", "false");
      if (back) { button.focus({ preventScroll: true }); }
    }
    function choose(row) {
      if (!row) { return; }
      select.value = row.value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      close(true);
      var phone = wrapper.parentNode.querySelector("[data-phone-number]");
      if (phone) { phone.focus(); }   // after the code, the number
    }

    select.addEventListener("change", showChosen);   // a value set by a script shows too
    if (select.form) { select.form.addEventListener("reset", function () { setTimeout(showChosen); }); }
    button.addEventListener("click", function () { if (panel.hidden) { open(); } else { close(true); } });
    button.addEventListener("keydown", function (event) {
      if (event.key === "ArrowDown" || event.key === "ArrowUp") { event.preventDefault(); open(); }
    });
    search.addEventListener("input", filter);
    // The search box is not a field of the form: its typing must not look like a change of the form.
    search.addEventListener("change", function (event) { event.stopPropagation(); });
    search.addEventListener("keydown", function (event) {
      var left = visible();
      var index = left.indexOf(active);
      if (event.key === "ArrowDown" || event.key === "ArrowUp") {
        event.preventDefault();
        if (left.length) { setActive(left[(index + (event.key === "ArrowDown" ? 1 : -1) + left.length) % left.length]); }
      } else if (event.key === "Enter") {
        event.preventDefault();
        choose(active);
      } else if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        close(true);
      }
    });
    list.addEventListener("mousedown", function (event) { event.preventDefault(); });
    list.addEventListener("click", function (event) {
      var item = event.target.closest(".picker-option");
      if (item) { choose(rows.find(function (row) { return row.item === item; })); }
    });
    wrapper.addEventListener("focusout", function (event) {
      if (!wrapper.contains(event.relatedTarget)) { close(false); }
    });
    showChosen();
  }

  // Nothing chosen yet on the person's own time zone: offer the browser's (AUTH-045).
  function suggest(select) {
    var zone = browserZone();
    var option = Array.from(select.options).find(function (item) { return item.value === zone; });
    if (select.value !== "" || !zone || !option) { return; }
    var hint = make("p", "form-help timezone-suggestion");
    hint.appendChild(document.createTextNode((select.dataset.suggestText || "").replace("%(zone)s", option.dataset.label || zone) + " "));
    var button = make("button", "button-secondary button-small", select.dataset.suggestButton);
    button.type = "button";
    button.addEventListener("click", function () {
      select.value = zone;
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    select.addEventListener("change", function () { hint.remove(); });
    hint.appendChild(button);
    select.parentNode.insertBefore(hint, select.nextSibling);
  }

  document.querySelectorAll("select[data-country-picker]").forEach(build);
  document.querySelectorAll("select[data-suggest-browser]").forEach(suggest);
})();
