// Drag cards between board columns with a finger (D-164; CRM-015, PRO-059).
// Browsers do not give phones a reliable HTML drag. Here: press and hold a card, move it, let go over a column.
// The script sends the same drag events a mouse sends, so each board keeps one set of rules (its own script).
(function () {
  "use strict";
  var HOLD_MS = 280;      // how long to press before the card lifts
  var SLOP_PX = 10;       // moving more than this before the card lifts is a scroll, not a drag
  var EDGE_PX = 56;       // near an edge the board (sideways) or the page (up and down) scrolls
  var state = null;

  function fire(type, target, touch) {
    var event = new Event(type, { bubbles: true, cancelable: true });
    event.dataTransfer = { effectAllowed: "move", dropEffect: "move", setData: function () {}, getData: function () { return ""; } };
    event.clientX = touch ? touch.clientX : 0;
    event.clientY = touch ? touch.clientY : 0;
    event.relatedTarget = null;
    target.dispatchEvent(event);
  }

  function under(touch) {
    return document.elementFromPoint(touch.clientX, touch.clientY);
  }

  function lift() {
    var card = state.card;
    var box = card.getBoundingClientRect();
    state.active = true;
    state.offsetX = state.touch.clientX - box.left;
    state.offsetY = state.touch.clientY - box.top;
    state.ghost = card.cloneNode(true);
    state.ghost.removeAttribute("id");
    state.ghost.setAttribute("aria-hidden", "true");
    state.ghost.classList.add("drag-ghost");
    state.ghost.style.width = box.width + "px";
    document.body.appendChild(state.ghost);
    card.draggable = true;            // the board scripts look for a draggable card
    fire("dragstart", card, state.touch);
    card.draggable = false;
    card.classList.add("is-dragging");
    if (navigator.vibrate) { navigator.vibrate(15); }
    follow();
    state.timer = setInterval(scrollAtEdges, 16);
  }

  function follow() {
    state.ghost.style.left = state.touch.clientX - state.offsetX + "px";
    state.ghost.style.top = state.touch.clientY - state.offsetY + "px";
    var over = under(state.touch);
    if (over !== state.over) {
      if (state.over) { fire("dragleave", state.over, state.touch); }
      state.over = over;
    }
    if (over) { fire("dragover", over, state.touch); }
  }

  function scrollAtEdges() {
    var box = state.board.getBoundingClientRect();
    var x = state.touch.clientX;
    var y = state.touch.clientY;
    if (x > Math.min(box.right, window.innerWidth) - EDGE_PX) { state.board.scrollLeft += 9; }
    else if (x < Math.max(box.left, 0) + EDGE_PX) { state.board.scrollLeft -= 9; }
    if (y > window.innerHeight - EDGE_PX * 2) { window.scrollBy(0, 9); }
    else if (y < EDGE_PX * 2) { window.scrollBy(0, -9); }
    follow();
  }

  function finish(dropped) {
    if (!state) { return; }
    var done = state;
    clearTimeout(done.hold);
    clearInterval(done.timer);
    state = null;
    done.card.draggable = true;
    if (!done.active) { return; }
    done.ghost.remove();
    done.card.classList.remove("is-dragging");
    var target = under(done.touch);
    if (dropped && target) { fire("drop", target, done.touch); }
    else if (done.over) { fire("dragleave", done.over, done.touch); }
    fire("dragend", done.card, done.touch);
    // The finger lifting over a card is also a click: do not open the card that was just moved.
    var swallow = function (event) { event.preventDefault(); event.stopPropagation(); };
    document.addEventListener("click", swallow, true);
    setTimeout(function () { document.removeEventListener("click", swallow, true); }, 350);
  }

  document.querySelectorAll(".lead-board, .board").forEach(function (board) {
    board.addEventListener("touchstart", function (event) {
      if (state) { finish(false); }
      var card = event.target.closest("[draggable='true']");
      if (!card || event.touches.length !== 1 || event.target.closest("button, select, input, textarea, summary, label")) { return; }
      var touch = event.touches[0];
      card.draggable = false;         // the browser's own long-press drag must not start as well
      state = { card: card, board: board, touch: touch, startX: touch.clientX, startY: touch.clientY, active: false, over: null };
      state.hold = setTimeout(lift, HOLD_MS);
    }, { passive: true });
    board.addEventListener("contextmenu", function (event) {
      if (state) { event.preventDefault(); }
    });
  });
  document.addEventListener("touchmove", function (event) {
    if (!state) { return; }
    var touch = event.touches[0];
    if (!state.active) {
      if (Math.abs(touch.clientX - state.startX) > SLOP_PX || Math.abs(touch.clientY - state.startY) > SLOP_PX) { finish(false); }
      return;
    }
    event.preventDefault();           // the page must not scroll under the card
    state.touch = touch;
    follow();
  }, { passive: false });
  document.addEventListener("touchend", function () { finish(true); });
  document.addEventListener("touchcancel", function () { finish(false); });
})();
