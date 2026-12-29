/* Who saw a post (POR-027): a post that stays on the screen for a moment was seen. The page tells the server once for
   each post. Opening the page is not enough: the posts further down were not read yet. */
(function () {
  "use strict";
  const READ_MS = 1500;
  const SEND_MS = 800; // posts seen together go in one request
  const page = document.querySelector("[data-seen-url]");
  if (!page || !window.IntersectionObserver || !window.fetch) return;
  const timers = new Map();
  let waiting = [];
  let sending = null;

  function send() {
    const token = page.querySelector("input[name=csrfmiddlewaretoken]");
    const name = page.querySelector(".review-name");
    const body = new URLSearchParams();
    waiting.forEach(function (post) { body.append("post", post); });
    if (name && name.value) body.append("typed_name", name.value);
    waiting = [];
    sending = null;
    // keepalive: it is still sent when the person leaves. If it fails, nothing is shown: it changes nothing for them.
    fetch(page.dataset.seenUrl, {
      method: "POST", body: body, credentials: "same-origin", keepalive: true,
      headers: { "X-CSRFToken": token ? token.value : "" }
    }).catch(function () {});
  }

  const observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      const card = entry.target;
      // Half of the post is in view, or it fills half of the screen (a long post on a phone).
      const seen = entry.isIntersecting &&
        (entry.intersectionRatio >= 0.5 || entry.intersectionRect.height >= window.innerHeight / 2);
      if (!seen) {
        window.clearTimeout(timers.get(card));
        timers.delete(card);
      } else if (!timers.has(card)) {
        timers.set(card, window.setTimeout(function () {
          if (document.hidden) { timers.delete(card); return; }
          observer.unobserve(card);
          waiting.push(card.dataset.post);
          if (!sending) sending = window.setTimeout(send, SEND_MS);
        }, READ_MS));
      }
    });
  }, { threshold: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1] });
  page.querySelectorAll("[data-post]").forEach(function (card) { observer.observe(card); });
})();
