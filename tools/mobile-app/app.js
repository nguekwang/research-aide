// Loaded in every page of a mobile app by tools/mobile_app.py (.claude/rules/mobile-apps.md).
// The site's header becomes a sidebar that opens from a floating menu button: closed, nothing of
// the header shows; open, it shows only the settings (theme, language). The header element itself
// is reused, so the site's own scripts keep finding their controls where they put them.
// The selectors and the button's label come from this script's data-* attributes.
(function () {
  var me = document.currentScript;
  var HEADER = me.getAttribute('data-header');
  var SETTINGS = me.getAttribute('data-settings');
  var LABEL = me.getAttribute('data-menu-label');

  function build() {
    var side = document.querySelector(HEADER);
    if (!side) return;
    if (!side.id) side.id = 'app-sidebar';
    side.classList.add('app-sidebar');
    side.hidden = true;

    var button = document.createElement('button');
    button.type = 'button';
    button.className = 'app-menu';
    button.setAttribute('aria-label', LABEL);
    button.setAttribute('aria-controls', side.id);
    button.setAttribute('aria-expanded', 'false');
    for (var i = 0; i < 3; i++) button.appendChild(document.createElement('span'));

    // Everything in the header but the settings stays out of the sidebar. Checked on each
    // opening, because the site's scripts may add or replace parts of the header.
    function onlySettings() {
      var settings = side.querySelector(SETTINGS);
      Array.prototype.forEach.call(side.children, function (child) {
        var keep = settings && (child === settings || child.contains(settings));
        child.style.display = keep ? '' : 'none';
      });
    }
    function open(yes) {
      if (yes) onlySettings();
      side.hidden = !yes;
      button.setAttribute('aria-expanded', yes ? 'true' : 'false');
    }
    button.addEventListener('click', function () {
      open(side.hidden);
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !side.hidden) {
        open(false);
        button.focus();
      }
    });
    document.addEventListener('click', function (e) {
      if (!side.hidden && !side.contains(e.target) && !button.contains(e.target)) open(false);
    });
    document.body.appendChild(button);
  }

  // Deferred scripts run before DOMContentLoaded, so this listener runs after the ones the
  // site's own <head> scripts added, once they have put their controls into the header.
  if (document.readyState === 'complete') build();
  else document.addEventListener('DOMContentLoaded', build);
})();
