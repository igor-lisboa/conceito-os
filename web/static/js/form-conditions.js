/* Fields that only make sense with another answer (FIN-014, D-166).
   data-show-when="repeats=on; frequency=monthly; repeat_on=day_of_month" shows the block when every part is true.
   "a|b" accepts either value, and "||" separates two complete conditions. A hidden block is disabled, so its
   fields are not sent: only the visible choice counts. The server applies the same rule without this script. */
(function () {
  "use strict";
  function valueOf(form, name) {
    var fields = Array.from(form.elements).filter(function (field) { return field.name === name; });
    var checkable = fields.filter(function (field) { return field.type === "checkbox" || field.type === "radio"; });
    if (checkable.length) {
      var on = checkable.find(function (field) { return field.checked; });
      return on ? on.value : "";
    }
    return fields.length ? fields[0].value : "";
  }
  function holds(form, condition) {
    return condition.split("||").some(function (option) {
      return option.split(";").every(function (part) {
        var pair = part.split("=");
        return pair[1].trim().split("|").indexOf(valueOf(form, pair[0].trim())) !== -1;
      });
    });
  }
  document.querySelectorAll("form").forEach(function (form) {
    var blocks = form.querySelectorAll("[data-show-when]");
    if (!blocks.length) { return; }
    function sync() {
      blocks.forEach(function (block) {
        var shown = holds(form, block.getAttribute("data-show-when"));
        block.hidden = !shown;
        block.querySelectorAll("input, select, textarea").forEach(function (field) { field.disabled = !shown; });
      });
    }
    form.addEventListener("change", sync);
    sync();
  });
  /* data-options-follow="entry_type": the list offers only the options whose data-option-for is the value of that
     field. The others are taken out, not hidden, because phones still show hidden options. */
  document.querySelectorAll("select[data-options-follow]").forEach(function (select) {
    var leader = select.form.elements[select.getAttribute("data-options-follow")];
    var options = Array.from(select.options);
    function narrow() {
      var chosen = select.value;
      options.forEach(function (option) { option.remove(); });
      options.forEach(function (option) {
        var owner = option.getAttribute("data-option-for");
        if (!owner || owner === leader.value) { select.appendChild(option); }
      });
      select.value = chosen;
      if (select.selectedIndex === -1) { select.selectedIndex = 0; }
    }
    leader.addEventListener("change", narrow);
    narrow();
  });
})();
