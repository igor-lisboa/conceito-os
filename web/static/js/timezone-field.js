/* Time zone field (Igor, 2026-12-28): the searchable picker in app.js shows the list (the same component as the
   country picker). This script adds one thing only: on the personal field, when nothing is chosen yet, a hint offers
   the browser's zone (AUTH-045). Without JavaScript the plain select still works. */
(function () {
  function suggestBrowserZone(select) {
    if (select.value !== '') { return; }
    var browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    var known = Array.prototype.some.call(select.options, function (option) { return option.value === browserZone; });
    if (!browserZone || !known) { return; }
    var hint = document.createElement('p');
    hint.className = 'form-help timezone-suggestion';
    hint.appendChild(document.createTextNode((select.getAttribute('data-suggest-text') || '').replace('%(zone)s', browserZone) + ' '));
    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'button-secondary button-small';
    button.textContent = select.getAttribute('data-suggest-button') || '';
    button.addEventListener('click', function () {
      select.value = browserZone;
      select.dispatchEvent(new Event('change', { bubbles: true }));
      hint.remove();
    });
    hint.appendChild(button);
    select.parentNode.insertBefore(hint, select.nextSibling);
  }

  document.querySelectorAll('select[data-suggest-browser]').forEach(suggestBrowserZone);
})();
