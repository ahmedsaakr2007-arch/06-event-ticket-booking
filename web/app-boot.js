/* Gatepass web app, last part: the router for the gate, the fan site and the organizer console. */
(function () {
  'use strict';
  var GP = window.GP, shellMode = '';
  function root() { return document.getElementById('root'); }
  function parts() { return (location.hash || '').replace(/^#\/?/, '').split('/'); }
  function route() {
    var p = parts(), r = root();
    if (p[0] === 'gate' || (!p[0] && !localStorage.getItem('gp_mode'))) { shellMode = ''; GP.gate(r); return; }
    var mode = p[0] === 'o' ? 'org' : 'fan';
    if (!p[0]) { location.hash = localStorage.getItem('gp_mode') === 'org' ? '#/o/dashboard' : '#/home'; return; }
    if (shellMode !== mode) { shellMode = mode; GP.mode = mode; if (mode === 'org') GP.orgShell(r); else GP.fanShell(r); }
    var mount = document.getElementById('content');
    if (!mount) return;
    K.clear(mount); mount.classList.remove('enter'); void mount.offsetWidth; mount.classList.add('enter');
    var table = mode === 'org' ? GP.ORG : GP.PAGES, name = mode === 'org' ? (p[1] || 'dashboard') : p[0];
    var fn = table[name] || (mode === 'org' ? table.dashboard : table.home);
    try { fn(mount); } catch (e) { K.fail(e); }
    if (mode === 'org') GP.markOrg(); else { GP.paintBasketNav(); GP.markFan(name, name === 'browse' ? p[2] : ''); }
    window.scrollTo(0, 0);
    if (window.I18N) I18N.apply();
  }
  window.addEventListener('hashchange', route);
  K.refresh = route;
  function start() { route(); if (window.I18N) I18N.apply(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
