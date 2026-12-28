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
      column.querySelector(".column-count").textContent = cards.length;
      var empty = column.querySelector(".column-empty");
      if (empty) {
        empty.hidden = cards.length > 0;
      }
    });
  }

  function putBack(card, column) {
    column.insertBefore(card, column.querySelector(".column-empty"));
    refreshColumns();
  }

  function send(card, column, stage) {
    var body = new URLSearchParams({ stage: stage, csrfmiddlewaretoken: csrfToken() });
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
    if (column === origin) {
      return;
    }
    column.insertBefore(dragged, column.querySelector(".column-empty"));
    refreshColumns();
    send(dragged, origin, column.getAttribute("data-stage"));
  });

  board.addEventListener("dragend", function () {
    dragged = null;
    origin = null;
    clearHighlight();
  });
})();
