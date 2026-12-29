// Refreshes the chat threads every few seconds (DLV-046, POR-026, ARC-017).
// The interval comes from REALTIME_POLL_SECONDS (data-poll-seconds on the body). 0 turns polling off.
// Only the thread fragment is replaced: a draft in the message box is never touched.
(function () {
  "use strict";
  var seconds = parseInt(document.body.getAttribute("data-poll-seconds") || "5", 10);
  var threads = document.querySelectorAll("[data-poll-url]");
  function toEnd(thread) {
    thread.scrollTop = thread.scrollHeight;
  }

  threads.forEach(function (thread) {
    toEnd(thread); // a conversation opens on its latest message
    var box = thread.closest("details");
    if (box) {
      box.addEventListener("toggle", function () { toEnd(thread); });
    }
  });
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
        // An unchanged thread is left alone, so focus and scroll stay where they are.
        var text = html === null ? "" : html.replace(/value="[^"]*"/g, "");
        if (html !== null && thread.lastText !== text) {
          var atEnd = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 40;
          var isNew = thread.lastText !== undefined;
          thread.innerHTML = html;
          thread.lastText = text;
          var box = thread.closest("details");
          if (isNew && box && !box.open) {
            box.open = true; // a message arrived in a closed chat
          }
          if (atEnd) {
            toEnd(thread);
          }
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
