// Social networks of a client (CLI-027): add and remove accounts without leaving the page.
// Without this script each network has one empty line to add an account, and clearing a line removes the account.
(function () {
  "use strict";
  document.querySelectorAll("[data-account-group]").forEach(function (group) {
    var rows = group.querySelector("[data-account-rows]");
    var add = group.querySelector("[data-account-add]");
    var blank = rows.lastElementChild;
    blank.remove();
    blank.querySelector("[data-account-remove]").hidden = false;
    rows.querySelectorAll("[data-account-remove]").forEach(function (button) { button.hidden = false; });
    add.hidden = false;
    add.addEventListener("click", function () {
      var row = blank.cloneNode(true);
      rows.appendChild(row);
      row.querySelector("input[type=text]").focus();
    });
    rows.addEventListener("click", function (event) {
      var button = event.target.closest("[data-account-remove]");
      if (!button) { return; }
      button.closest("[data-account-row]").remove();
      add.focus();
    });
  });
})();
