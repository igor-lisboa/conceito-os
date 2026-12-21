// Refreshes the chat threads every few seconds (DLV-046, POR-026, ARC-017).
// The interval comes from REALTIME_POLL_SECONDS (data-poll-seconds on the body). 0 turns polling off.
// Only the thread fragment is replaced: a draft in the message box is never touched.
(function () {
  "use strict";
  var seconds = parseInt(document.body.getAttribute("data-poll-seconds") || "5", 10);
  var threads = document.querySelectorAll("[data-poll-url]");
  if (!seconds || seconds <= 0 || !threads.length || !window.fetch) {
    return;
  }

  function refresh(thread) {
    // An author is editing a message in this thread: keep it, the next tick tries again (POR-024).
    if (thread.querySelector("details.chat-own[open]")) {
      return;
    }
    fetch(thread.getAttribute("data-poll-url"), {
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch" }
    })
      .then(function (response) {
        return response.ok ? response.text() : null;
      })
      .then(function (html) {
        if (html !== null) {
          thread.innerHTML = html;
        }
      })
      .catch(function () {
        // Keep the last thread on screen; the next tick tries again.
      });
  }

  setInterval(function () {
    if (document.hidden) {
      return;
    }
    threads.forEach(refresh);
  }, seconds * 1000);
})();
