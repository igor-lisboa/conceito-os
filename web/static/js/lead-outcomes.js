// CRM outcomes by month (Igor, 2026-12-28): a month's leads load the first time the month is opened.
// The months sit inside the Contract signed and Declined columns (D-165). Without this script each month
// links to its own page, which lists the same leads.
(function () {
  "use strict";
  if (!window.fetch) {
    return;
  }
  document.addEventListener("toggle", function (event) {
    var month = event.target;
    if (!month.matches || !month.matches("details.outcome-month[open]")) {
      return;
    }
    var list = month.querySelector(".outcome-list");
    if (!list || list.getAttribute("data-loaded") === "1") {
      return;
    }
    list.setAttribute("data-loaded", "1");
    list.textContent = list.getAttribute("data-loading") || "";
    fetch(month.getAttribute("data-load-url"), {
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch" }
    })
      .then(function (response) {
        if (!response.ok) {
          throw new Error("status " + response.status);
        }
        return response.text();
      })
      .then(function (html) {
        list.innerHTML = html;
      })
      .catch(function () {
        list.removeAttribute("data-loaded");
        list.textContent = list.getAttribute("data-error") || "";
      });
  }, true);
})();
