/* A long form in steps on a phone (PRO-063). The form has data-steps="Text|Media|...": the names of the steps, and
   each part of it says its step with data-step="1". The last step has no fields: it lists what was filled in.
   On a computer, and without JavaScript, the whole form is on the page and this file changes nothing. */
(function () {
  "use strict";
  var form = document.querySelector("form[data-steps]");
  if (!form) { return; }
  var phone = window.matchMedia("(max-width: 760px)");
  var names = form.getAttribute("data-steps").split("|");
  var parts = Array.from(form.querySelectorAll("[data-step]"));
  var bar = form.querySelector("[data-steps-bar]");
  var title = bar.querySelector("[data-steps-title]");
  var count = bar.querySelector("[data-steps-count]");
  var review = form.querySelector("[data-steps-review]");
  var back = form.querySelector("[data-steps-back]");
  var next = form.querySelector("[data-steps-next]");
  var final = Array.from(form.querySelectorAll("[data-steps-final]"));
  var current = 1;

  function stepOf(element) {
    var part = element.closest("[data-step]");
    return part ? Number(part.getAttribute("data-step")) : 1;
  }

  /* The answer as the person reads it: the text of the options, never their codes. */
  function answer(field) {
    var choices = Array.from(field.querySelectorAll("input[type=checkbox], input[type=radio]"));
    if (choices.length) {
      return choices.filter(function (choice) { return choice.checked && !choice.closest("[hidden]"); }).map(function (choice) {
        var group = choice.closest(".network-formats-group");
        var name = choice.closest("label").querySelector("span");
        var person = name.cloneNode(true);
        person.querySelectorAll("[aria-hidden], noscript").forEach(function (extra) { extra.remove(); });
        return (group ? group.querySelector("legend").textContent.trim() + ": " : "") + person.textContent.trim();
      }).join(", ");
    }
    var input = field.querySelector("input, select, textarea");
    if (!input || !input.value) { return ""; }
    if (input.tagName === "SELECT") { return input.options[input.selectedIndex].text; }
    if (input.type === "datetime-local") {
      return new Date(input.value).toLocaleString(document.documentElement.lang, { dateStyle: "medium", timeStyle: "short" });
    }
    return input.value;
  }

  function fillReview() {
    var list = review.querySelector("dl");
    list.textContent = "";
    form.querySelectorAll("[data-step] .form-field").forEach(function (field) {
      var label = field.querySelector("legend, label");
      if (!label) { return; }
      var term = document.createElement("dt");
      var value = document.createElement("dd");
      term.textContent = label.textContent.trim();
      value.textContent = answer(field) || review.getAttribute("data-empty");
      list.append(term, value);
    });
  }

  function show(step, focus) {
    current = step;
    var last = step === names.length;
    parts.forEach(function (part) { part.classList.toggle("step-away", phone.matches && stepOf(part) !== step); });
    form.classList.toggle("in-steps", phone.matches);
    bar.hidden = !phone.matches;
    review.hidden = !(phone.matches && last);
    back.hidden = !phone.matches || step === 1;
    next.hidden = !phone.matches || last;
    final.forEach(function (button) { button.hidden = phone.matches && !last; });
    form.querySelectorAll("[data-steps-only]").forEach(function (item) { item.hidden = !(phone.matches && last); });
    if (!phone.matches) { return; }
    title.textContent = names[step - 1];
    count.textContent = bar.getAttribute("data-count").replace("{step}", step).replace("{total}", names.length);
    if (last) { fillReview(); }
    if (focus) {
      title.focus({ preventScroll: true });
      bar.scrollIntoView({ block: "start" });
    }
  }

  /* The browser's own message appears on the first wrong field of this step. */
  function stepIsRight() {
    return Array.from(form.elements).every(function (field) {
      return !field.closest("[data-step]") || stepOf(field) !== current || field.reportValidity();
    });
  }

  next.addEventListener("click", function () { if (stepIsRight()) { show(current + 1, true); } });
  back.addEventListener("click", function () { show(current - 1, true); });
  /* Enter in a text field goes to the next step instead of saving a half-written post. */
  form.addEventListener("keydown", function (event) {
    if (!phone.matches || event.key !== "Enter" || current === names.length) { return; }
    if (event.target.tagName !== "INPUT" || event.target.type === "checkbox" || event.target.type === "radio") { return; }
    event.preventDefault();
    next.click();
  });
  /* The browser cannot point at a field that is not on the screen, so its step opens first. */
  form.addEventListener("invalid", function (event) {
    if (phone.matches && stepOf(event.target) !== current) { show(stepOf(event.target), false); }
  }, true);
  phone.addEventListener("change", function () { show(current, false); });

  var wrong = form.querySelector("[data-step] .errorlist");
  show(wrong ? stepOf(wrong) : 1, false);
})();
