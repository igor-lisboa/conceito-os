// "Copy message": copies the text kept in data-copy, and says so on the button (CRM-020).
document.querySelectorAll("[data-copy]").forEach(function (button) {
  "use strict";
  button.addEventListener("click", function () {
    var text = button.getAttribute("data-copy");
    function done() { button.textContent = button.getAttribute("data-copied"); }
    function byHand() {
      var field = document.createElement("textarea");
      field.value = text;
      field.className = "visually-hidden";
      button.after(field);
      field.select();
      if (document.execCommand("copy")) { done(); }
      field.remove();
      button.focus();
    }
    if (navigator.clipboard) { navigator.clipboard.writeText(text).then(done, byHand); } else { byHand(); }
  });
});
