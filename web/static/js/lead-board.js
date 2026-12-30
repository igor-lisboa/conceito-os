// The CRM board: drag a lead card to another column (CRM-015, CRM-017; DLV-060).
// The same move is also a form on each card (the keyboard path), so the board works without this script.
// A move that the server refuses puts the card back in its column and says so in the status line.
(function () {
  "use strict";
  var board = document.querySelector(".lead-board");
  var status = document.getElementById("board-status");
  if (!board || !status || !window.fetch) {
    return;
  }
  var errorText = board.getAttribute("data-error-text") || "";
  var dragged = null;
  var origin = null;

  function csrfToken() {
    var input = document.querySelector("input[name=csrfmiddlewaretoken]");
    return input ? input.value : "";
  }

  function say(text, isError) {
    status.textContent = text;
    status.className = "message " + (isError ? "message-error" : "message-success");
    status.hidden = false;
  }

  function refreshColumns() {
    board.querySelectorAll(".lead-column").forEach(function (column) {
      var cards = column.querySelectorAll(".lead-card");
      var count = column.querySelector(".column-count"); // Contract signed and Declined have none (D-165)
      if (count) {
        count.textContent = cards.length;
      }
      var empty = column.querySelector(".column-empty");
      if (empty) {
        empty.hidden = cards.length > 0 || !!column.querySelector(".outcome-month");
      }
    });
  }

  // The board comes from the server again, so the buttons, the stage menu, the convert button, the months
  // and the counts match the saved state without a page reload (Igor, 2026-12-28).
  function refreshFromServer() {
    return fetch(window.location.href, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
      .then(function (response) {
        return response.ok ? response.text() : "";
      })
      .then(function (html) {
        if (!html) {
          return;
        }
        var fresh = new DOMParser().parseFromString(html, "text/html");
        var freshBoard = fresh.querySelector(".lead-board");
        if (!freshBoard) {
          return;
        }
        var open = Array.from(board.querySelectorAll(".outcome-month[open]")).map(function (month) {
          return month.getAttribute("data-load-url");
        });
        board.innerHTML = freshBoard.innerHTML;
        // The months that were open stay open (lead-outcomes.js loads them again).
        board.querySelectorAll(".outcome-month").forEach(function (month) {
          month.open = open.indexOf(month.getAttribute("data-load-url")) !== -1;
        });
      })
      .catch(function () {
        // The move itself was saved; if the refresh fails the page still shows what was sent.
      });
  }

  // A card sits in its column, or in an open month of it.
  function putBack(card, home) {
    home.insertBefore(card, home.querySelector(".column-empty"));
    refreshColumns();
  }

  // A lead goes to Declined only with the reason (CRM-010). Closing the question leaves the card where it was.
  function move(card, home, stage) {
    var dialog = document.getElementById("decline-dialog");
    if (stage !== "declined" || !dialog || !dialog.showModal) {
      send(card, home, stage, "");
      return;
    }
    var reason = document.getElementById("decline-reason");
    var name = card.querySelector(".lead-card-heading strong");
    document.getElementById("decline-lead").textContent = name ? name.textContent.trim() : "";
    reason.value = "";
    dialog.returnValue = "";
    dialog.addEventListener("close", function () {
      if (dialog.returnValue === "move" && reason.value.trim()) {
        send(card, home, stage, reason.value);
      } else {
        putBack(card, home);
      }
    }, { once: true });
    dialog.showModal();
    reason.focus();
  }

  function send(card, column, stage, reason) {
    var body = new URLSearchParams({ stage: stage, reason: reason, csrfmiddlewaretoken: csrfToken() });
    fetch(card.getAttribute("data-move-url"), {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch", "X-CSRFToken": csrfToken() },
      body: body
    })
      .then(function (response) {
        return response.json().then(function (data) {
          return { ok: response.ok && data.ok, data: data };
        }, function () {
          return { ok: false, data: {} };
        });
      })
      .then(function (result) {
        if (result.ok) {
          say(result.data.message, false);
          refreshFromServer();
          return;
        }
        putBack(card, column);
        say((result.data && result.data.message) || errorText, true);
      })
      .catch(function () {
        putBack(card, column);
        say(errorText, true);
      });
  }

  // The stage form on each card: the same move as the drag, without a page reload.
  board.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form.classList || !form.classList.contains("lead-stage-form")) {
      return;
    }
    var card = form.closest(".lead-card");
    var select = form.querySelector("select[name=stage]");
    if (!card || !select || !window.fetch) {
      return;
    }
    event.preventDefault();
    var column = card.closest(".lead-column");
    if (!column || select.value === column.getAttribute("data-stage")) {
      return;
    }
    move(card, card.parentNode, select.value);
  });

  board.addEventListener("dragstart", function (event) {
    var card = event.target.closest(".lead-card[draggable='true']");
    if (!card) {
      return;
    }
    dragged = card;
    origin = card.parentNode;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", card.getAttribute("data-lead-id"));
  });

  // UXC-13: the column being hovered gets the same dashed outline as the content board (.drop-ok).
  function clearHighlight() {
    board.querySelectorAll(".lead-column.drop-ok").forEach(function (column) {
      column.classList.remove("drop-ok");
    });
  }

  board.addEventListener("dragover", function (event) {
    var column = event.target.closest(".lead-column");
    if (dragged && column) {
      event.preventDefault();
      if (!column.classList.contains("drop-ok")) {
        clearHighlight();
        column.classList.add("drop-ok");
      }
    }
  });

  board.addEventListener("dragleave", function (event) {
    var column = event.target.closest(".lead-column");
    if (column && !column.contains(event.relatedTarget)) {
      column.classList.remove("drop-ok");
    }
  });

  board.addEventListener("drop", function (event) {
    clearHighlight();
    var column = event.target.closest(".lead-column");
    if (!dragged || !column) {
      return;
    }
    event.preventDefault();
    if (column === origin.closest(".lead-column")) {
      return;
    }
    column.insertBefore(dragged, column.querySelector(".column-empty"));
    refreshColumns();
    move(dragged, origin, column.getAttribute("data-stage"));
  });

  board.addEventListener("dragend", function () {
    dragged = null;
    origin = null;
    clearHighlight();
  });
})();
