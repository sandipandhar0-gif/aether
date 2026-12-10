/* AETHER app detection — the one place that decides "this page runs as the installed app".
   Load it in the page head, before the page draws, so the CSS rule html.is-app can act at once.
   app.js reads window.AETHER_APP; style.css keys off html.is-app. Do not repeat this check elsewhere. */
(function () {
  var isApp = false;
  try {
    isApp = Boolean(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform())
      || /;\s*wv\)/i.test(navigator.userAgent)
      || /\bAETHER\//i.test(navigator.userAgent)
      || location.protocol === 'capacitor:' || location.protocol === 'file:'
      || navigator.standalone === true
      || Boolean(window.matchMedia && (window.matchMedia('(display-mode: standalone)').matches || window.matchMedia('(display-mode: minimal-ui)').matches));
  } catch (error) {
    isApp = false;
  }
  window.AETHER_APP = isApp;
  if (isApp) document.documentElement.classList.add('is-app');
})();
