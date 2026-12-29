// The production board: move a card to another column without a page reload (PRO-059, PRO-060, D-183).
// The card moves at once and the server is asked. If it says no, the card goes back and the reason is shown.
// Some columns ask for a reason, a date, a link or the approvers first (DLV-034): the dialog stays open, with what
// was typed, until the server accepts. The server checks every rule again; the Status tab of a post does the same move.
(function () {
  "use strict";
  var board = document.querySelector(".board");
  var dialog = document.getElementById("move-dialog");
  var status = document.getElementById("board-status");
  if (!board || !dialog || !status || !window.fetch) { return; }
  var form = document.getElementById("move-form");
  var formError = document.getElementById("move-error");
  var asked = null;      // the move waiting in the dialog: { card, column }
  var dragged = null;
  var saving = 0;        // moves sent and not answered yet: the board is read again after the last one
  var hideTimer = null;
  // What each kind of column asks for before the move (states-events.md, Board moves).
  var NEEDS = {
    adjustment: ["reason"],
    approved: ["reason", "approvers"],
    scheduled: ["scheduled_for"],
    published: ["link"]
  };
  // Moving an approved card out of approval asks for the confirmation (PRO-042).
  var NO_CONFIRM = { approved: true, scheduled: true, published: true };

  function say(text, isError) {
    clearTimeout(hideTimer);
    status.textContent = text;
    status.className = "message board-status " + (isError ? "message-error" : "message-success");
    status.hidden = false;
    if (!isError) { hideTimer = setTimeout(function () { status.hidden = true; }, 6000); }
  }

  function columnOf(node) { return node.closest(".column[data-column-id]"); }

  function allowed(card, column) {
    return (card.dataset.dropTargets || "").split(" ").indexOf(column.dataset.columnId) !== -1;
  }

  function approversOf(card) { return JSON.parse(card.dataset.approvers || "[]"); }

  function needsFor(card, column) {
    var kind = column.dataset.kind;
    var needs = (NEEDS[kind] || []).slice();
    if (card.dataset.approved === "1" && !NO_CONFIRM[kind]) { needs.push("confirmed"); }
    return needs.filter(function (name) { return name !== "approvers" || approversOf(card).length; });
  }

  // The board as the server has it now: counts, month folders, what each card may do next. Open folders, the
  // sideways position and the focused card stay as they were.
  function refresh() {
    return fetch(window.location.href, { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
      .then(function (response) { return response.ok ? response.text() : ""; })
      .then(function (html) {
        var fresh = html && new DOMParser().parseFromString(html, "text/html").querySelector(".board");
        if (!fresh || saving || dragged || asked) { return; }
        function folderKey(folder) { return columnOf(folder).dataset.columnId + "|" + folder.dataset.month; }
        var folders = new Map(Array.from(board.querySelectorAll(".month-folder")).map(function (folder) {
          return [folderKey(folder), folder.open];
        }));
        var focused = document.activeElement && document.activeElement.closest(".card-link");
        var left = board.scrollLeft;
        board.innerHTML = fresh.innerHTML;
        board.querySelectorAll(".month-folder").forEach(function (folder) {
          if (folders.has(folderKey(folder))) { folder.open = folders.get(folderKey(folder)); }
        });
        board.scrollLeft = left;
        if (focused) {
          var again = board.querySelector('.card-link[href="' + focused.getAttribute("href") + '"]');
          if (again) { again.focus({ preventScroll: true }); }
        }
      })
      .catch(function () {
        // The move was saved; only the refresh failed. The card is already in its new column.
      });
  }

  function place(card, column) {
    column.insertBefore(card, column.querySelector(".card-link, .month-folder, p"));
    column.scrollTop = 0;
  }

  function send(card, column, body) {
    var home = card.parentNode;
    var after = card.nextSibling;
    var url = board.dataset.moveTemplate.replace("00000000-0000-0000-0000-000000000000", card.dataset.contentId);
    saving += 1;
    place(card, column);
    card.classList.add("is-saving");
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch" },
      body: body
    })
      .then(function (response) {
        return response.json().then(function (data) { return { ok: response.ok && data.ok, message: data.message }; });
      })
      .catch(function () { return { ok: false, message: "" }; })
      .then(function (result) {
        saving -= 1;
        card.classList.remove("is-saving");
        if (!result.ok) { home.insertBefore(card, after && after.parentNode === home ? after : null); }
        return { ok: result.ok, message: result.message || (result.ok ? "" : board.dataset.errorText) };
      });
  }

  // A post with several accounts asks for the link on each one (PRO-062); otherwise there is one link.
  function askForLinks(card, wanted) {
    var accounts = wanted ? JSON.parse(card.dataset.linkAccounts || "[]") : [];
    var list = document.getElementById("move-link-list");
    list.textContent = "";
    accounts.forEach(function (account) {
      var label = document.createElement("label");
      var input = document.createElement("input");
      input.type = "url";
      input.name = "link_" + account.id;
      input.id = "move-link-" + account.id;
      input.maxLength = 500;
      input.required = true;
      label.htmlFor = input.id;
      label.textContent = account.label;
      list.appendChild(label);
      list.appendChild(input);
    });
    document.getElementById("move-links").hidden = !accounts.length;
    document.getElementById("move-link-one").hidden = accounts.length > 0;
    document.getElementById("move-link").required = wanted && !accounts.length;
  }

  function openDialog(card, column) {
    asked = { card: card, column: column };
    form.reset();
    formError.hidden = true;
    document.getElementById("move-column").value = column.dataset.columnId;
    dialog.querySelector("#move-dialog-card strong").textContent = card.dataset.title || "";
    var needs = needsFor(card, column);
    dialog.querySelectorAll("[data-needs]").forEach(function (block) {
      var name = block.dataset.needs;
      var wanted = needs.indexOf(name) !== -1;
      block.hidden = !wanted;
      block.querySelectorAll("input, textarea").forEach(function (input) {
        input.required = wanted && name !== "approvers";
      });
    });
    askForLinks(card, needs.indexOf("link") !== -1);
    var approvers = document.getElementById("move-approvers");
    approvers.textContent = "";
    approversOf(card).forEach(function (person) {
      var label = document.createElement("label");
      var box = document.createElement("input");
      box.type = "checkbox";
      box.name = "approvers";
      box.value = person.id;
      label.appendChild(box);
      label.appendChild(document.createTextNode(" " + person.label));
      approvers.appendChild(label);
    });
    dialog.showModal();
  }

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (!asked || form.getAttribute("aria-busy") === "true") { return; }
    var move = asked;
    var button = form.querySelector(".button-primary");
    form.setAttribute("aria-busy", "true");
    button.classList.add("is-sending");
    send(move.card, move.column, new URLSearchParams(new FormData(form))).then(function (result) {
      form.removeAttribute("aria-busy");
      button.classList.remove("is-sending");
      if (!result.ok) {
        formError.textContent = result.message;
        formError.hidden = false;
        if (!dialog.open) { asked = null; say(result.message, true); refresh(); }
        return;
      }
      asked = null;
      dialog.close();
      say(result.message, false);
      refresh();
    });
  });
  dialog.querySelector("[data-move-cancel]").addEventListener("click", function () {
    if (form.getAttribute("aria-busy") !== "true") { dialog.close(); }
  });
  // While the move is being sent there is nothing left to cancel: the answer closes the question or explains.
  dialog.addEventListener("cancel", function (event) {
    if (form.getAttribute("aria-busy") === "true") { event.preventDefault(); }
  });
  dialog.addEventListener("close", function () { if (form.getAttribute("aria-busy") !== "true") { asked = null; } });

  // One set of listeners on the board, so the cards of a refreshed board work too.
  function clearHighlight() {
    board.querySelectorAll(".drop-ok").forEach(function (column) { column.classList.remove("drop-ok"); });
  }
  board.addEventListener("dragstart", function (event) {
    var card = event.target.closest(".card-link[draggable='true']");
    if (!card) { return; }
    dragged = card;
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", card.dataset.contentId);
  });
  board.addEventListener("dragend", function () { dragged = null; clearHighlight(); });
  board.addEventListener("dragover", function (event) {
    var column = columnOf(event.target);
    if (!dragged || !column || !column.dataset.columnId || !allowed(dragged, column)) { return; }
    event.preventDefault();
    if (!column.classList.contains("drop-ok")) { clearHighlight(); column.classList.add("drop-ok"); }
  });
  board.addEventListener("dragleave", function (event) {
    var column = columnOf(event.target);
    if (column && !column.contains(event.relatedTarget)) { column.classList.remove("drop-ok"); }
  });
  board.addEventListener("drop", function (event) {
    var column = columnOf(event.target);
    var card = dragged;
    clearHighlight();
    if (!card || !column || !column.dataset.columnId || !allowed(card, column)) { return; }
    event.preventDefault();
    dragged = null;
    if (needsFor(card, column).length) { openDialog(card, column); return; }
    var body = new URLSearchParams({
      csrfmiddlewaretoken: form.querySelector("[name=csrfmiddlewaretoken]").value,
      column: column.dataset.columnId
    });
    send(card, column, body).then(function (result) {
      say(result.message, !result.ok);
      refresh();
    });
  });
})();
