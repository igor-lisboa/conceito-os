/* Time zone pickers (DLV-016, AUTH-047): a search box above each select, and, on the personal
   field only, a hint offering the browser's zone when nothing is chosen yet (AUTH-045).
   Labels come from data attributes so they stay translatable. Without JavaScript the plain select still works. */
(function () {
  function plain(text) {
    return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  }

  function enhance(select) {
    var all = Array.prototype.map.call(select.options, function (option) {
      return { value: option.value, text: option.text };
    });
    var label = select.id ? document.querySelector('label[for="' + select.id + '"]') : null;

    // UXC-08: the select is plain. The search box appears only when the person asks for it.
    var search = document.createElement('input');
    search.type = 'search';
    search.className = 'timezone-search';
    search.hidden = true;
    search.setAttribute('aria-label', select.getAttribute('data-search-label') || 'Search');
    search.placeholder = select.getAttribute('data-search-placeholder') || '';
    var status = document.createElement('p');
    status.className = 'form-help timezone-count';
    status.setAttribute('aria-live', 'polite');
    status.hidden = true;
    var open = document.createElement('button');
    open.type = 'button';
    open.className = 'button-secondary button-small timezone-search-open';
    if (select.id) { open.setAttribute('aria-controls', select.id); }
    open.textContent = select.getAttribute('data-search-label') || 'Search';
    open.addEventListener('click', function () {
      open.hidden = true;
      search.hidden = false;
      status.hidden = false;
      search.focus();
    });
    select.parentNode.insertBefore(open, select);
    select.parentNode.insertBefore(search, select);
    select.parentNode.insertBefore(status, select);
    if (label) { label.setAttribute('for', select.id); }

    function show(query) {
      var needle = plain(query.trim());
      var previous = select.value;
      var keep = all.filter(function (item) {
        return item.value === '' || item.value === previous || needle === '' || plain(item.text + ' ' + item.value.replace(/[_\/]/g, ' ')).indexOf(needle) !== -1;
      });
      select.innerHTML = '';
      keep.forEach(function (item) {
        var option = document.createElement('option');
        option.value = item.value;
        option.text = item.text;
        if (item.value === previous) { option.selected = true; }
        select.appendChild(option);
      });
      var template = select.getAttribute('data-count-text') || '%(count)d';
      status.textContent = template.replace('%(count)d', String(select.options.length));
    }
    search.addEventListener('input', function () { show(search.value); });
    show('');

    if (select.hasAttribute('data-suggest-browser') && select.value === '') {
      var browserZone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      var known = all.some(function (item) { return item.value === browserZone; });
      if (browserZone && known) {
        var hint = document.createElement('p');
        hint.className = 'form-help timezone-suggestion';
        hint.appendChild(document.createTextNode((select.getAttribute('data-suggest-text') || '').replace('%(zone)s', browserZone) + ' '));
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'button-secondary button-small';
        button.textContent = select.getAttribute('data-suggest-button') || 'Use this zone';
        button.addEventListener('click', function () {
          // A search may have hidden the zone from the list: clear it, so the zone is there to pick.
          search.value = '';
          show('');
          select.value = browserZone;
          hint.remove();
        });
        hint.appendChild(button);
        select.parentNode.insertBefore(hint, status.nextSibling);
      }
    }
  }

  document.querySelectorAll('select[data-timezone-field]').forEach(enhance);
})();
