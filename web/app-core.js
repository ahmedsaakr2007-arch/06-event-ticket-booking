/* Gatepass web app, part 1: shared helpers, posters, event cards, e-ticket QR, the gate and the two shells. */
(function () {
  'use strict';
  var h = K.h;
  var GP = window.GP = {PAGES: {}, ORG: {}, cache: {}};
  var I = K.registerIcon;
  I('chevr', 'M9 6l6 6-6 6');
  I('pin', 'M12 21s7-6.2 7-11.5A7 7 0 005 9.5C5 14.8 12 21 12 21zM12 12a2.5 2.5 0 100-5 2.5 2.5 0 000 5z');
  I('tag', 'M3 12V4h8l10 10-8 8zM7.5 8.5h.01');
  I('qr', 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h2v2h-2zM18 14h2v2h-2zM14 18h2v2h-2zM18 18h2v2h-2z');
  I('swap', 'M7 4L3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7');
  I('mega', 'M3 11v3a1 1 0 001 1h2l5 4V7L6 10H4a1 1 0 00-1 1zM15 9a4 4 0 010 6M18 6a8 8 0 010 12');
  I('door', 'M6 21V4a1 1 0 011-1h10a1 1 0 011 1v17M4 21h16M14 12h.01');
  I('pay', 'M3 7h18v10H3zM3 11h18M7 15h3');
  I('copy', 'M8 8h12v12H8zM4 16V4h12');
  I('building', 'M4 21V5l8-2v18M12 9h8v12M7 8h2M7 12h2M7 16h2M15 13h2M15 17h2');
  I('rocket', 'M5 19c1-4 3-6 5-7l4-4c3-3 5-4 6-4 0 1-1 3-4 6l-4 4c-1 2-3 4-7 5zM9 15l-2 4M14 10h.01');

  GP.mode = 'fan';
  GP.cid = function () { var v = parseInt(localStorage.getItem('gp_cid') || '0', 10); return isNaN(v) ? 0 : v; };
  GP.org = function () { return parseInt(localStorage.getItem('gp_org') || '1', 10) || 1; };
  /* Everything the visitor made lives in this browser. The demo server keeps a
     database per instance, so a request can land on an instance that never saw
     what they just did: the browser is what survives that. */
  GP.store = {
    get: function (k, d) { try { var v = localStorage.getItem('gp_' + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set: function (k, v) { try { localStorage.setItem('gp_' + k, JSON.stringify(v)); } catch (e) {} },
    del: function (k) { try { localStorage.removeItem('gp_' + k); } catch (e) {} }
  };
  GP.cardOf = function (ev) {
    return {id: ev.id, title: ev.title, subtitle: ev.subtitle, category: ev.category, starts_at: ev.starts_at, venue: ev.venue, city: ev.city,
      hue: ev.hue, from_price: ev.from_price, state: ev.state, left: ev.left, total: ev.total, rating: ev.rating, free: ev.free};
  };
  GP.savedList = function () { return GP.store.get('saved', []) || []; };
  GP.isSaved = function (id) { return GP.savedList().some(function (c) { return c.id === Number(id); }); };
  /* returns true when the event ended up saved */
  GP.toggleSaved = function (ev) {
    var a = GP.savedList(), n = Number(ev.id), i = -1;
    a.forEach(function (c, k) { if (c.id === n) i = k; });
    if (i >= 0) a.splice(i, 1); else a.push(GP.cardOf(ev));
    GP.store.set('saved', a);
    return i < 0;
  };
  function qs(o) { return Object.keys(o).filter(function (k) { return o[k] !== '' && o[k] !== null && o[k] !== undefined && o[k] !== false; }).map(function (k) { return k + '=' + encodeURIComponent(o[k] === true ? 1 : o[k]); }).join('&'); }
  GP.get = function (path, params) { var p = Object.assign({cid: GP.cid(), org: GP.org()}, params || {}); return K.api(path + '?' + qs(p)); };
  GP.post = function (path, body) { return K.api(path + '?' + qs({cid: GP.cid(), org: GP.org()}), body || {}); };
  GP.T = function (t) { return window.I18N && I18N.t ? I18N.t(t) : t; };
  GP.arg = function (i) { return decodeURIComponent((location.hash || '').replace(/^#\/?/, '').split('/')[i === undefined ? 1 : i] || ''); };
  GP.go = function (path) { location.hash = '#/' + path; };

  /* money is stored in cents */
  K.money = function (n, cur) { return K.num(n || 0, {style: 'currency', currency: cur || 'USD', currencyDisplay: 'narrowSymbol', maximumFractionDigits: n % 1 ? 2 : 2}); };
  GP.m = function (cents) { return K.money((cents || 0) / 100); };
  GP.m0 = function (cents) { return K.num((cents || 0) / 100, {style: 'currency', currency: 'USD', currencyDisplay: 'narrowSymbol', maximumFractionDigits: 0}); };
  function dd(s) { return new Date(String(s).slice(0, 16)); }
  GP.dateLong = function (s) { try { return dd(s).toLocaleDateString(K.locale(), {weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'}); } catch (e) { return s; } };
  GP.dateShort = function (s) { try { return dd(s).toLocaleDateString(K.locale(), {weekday: 'short', day: 'numeric', month: 'short'}); } catch (e) { return s; } };
  GP.dayMonth = function (s) { try { return dd(s).toLocaleDateString(K.locale(), {day: 'numeric', month: 'short'}); } catch (e) { return s; } };
  GP.time = function (s) { try { return dd(s).toLocaleTimeString(K.locale(), {hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  GP.when = function (s) { return GP.dateShort(s) + ' \u00B7 ' + GP.time(s); };
  GP.stamp = function (s) { try { return dd(s).toLocaleString(K.locale(), {day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'}); } catch (e) { return s; } };
  GP.n = function (v) { return K.num(v || 0); };
  GP.CATS = ['Music', 'Sports', 'Comedy', 'Theatre', 'Festival', 'Conference', 'Workshop', 'Family'];
  GP.catHue = {Music: 330, Sports: 150, Comedy: 40, Theatre: 275, Festival: 20, Conference: 210, Workshop: 175, Family: 95};
  GP.grad = function (hue) { return 'linear-gradient(135deg, hsl(' + hue + ' 72% 36%), hsl(' + ((hue + 48) % 360) + ' 70% 20%))'; };
  /* Real event photographs, one per category, kept in the repo (see img/events/CREDITS.md). */
  GP.catPhoto = {Music: 'music', Sports: 'sports', Comedy: 'comedy', Theatre: 'theatre', Theater: 'theatre', Festival: 'festival', Conference: 'conference', Workshop: 'workshop', Family: 'festival'};
  GP.photoKey = function (name) {
    var n = String(name || '').trim();
    n = n.charAt(0).toUpperCase() + n.slice(1).toLowerCase();
    return GP.catPhoto[n] || 'crowd';
  };
  GP.photo = function (c, kind) {
    var key = GP.photoKey(c && (c.category || c.name || c.type_name));
    if (kind === 'hero' && key === 'crowd') key = 'hero';
    return 'linear-gradient(180deg, rgba(6, 10, 24, .18) 0%, rgba(6, 10, 24, .52) 42%, rgba(6, 10, 24, .90) 100%), url("img/events/' + key + '.jpg") center / cover no-repeat';
  };
  GP.title = function (t, sub, right) { return h('div', {class: 'page-title'}, h('div', null, h('h2', null, t), sub ? h('p', null, sub) : null), right || null); };
  /* Two steps, because the demo is browse-only: choose seats, then the basket.
     There is no checkout step to promise. */
  GP.steps = function (active) {
    var box = h('div', {class: 'steps'});
    [['Choose seats', 1], ['Basket', 2]].forEach(function (s) {
      var cls = s[1] < active ? 'done' : s[1] === active ? 'on' : '';
      box.appendChild(h('span', cls ? {class: cls} : null, s[1] + '. ' + GP.T(s[0])));
    });
    return box;
  };

  GP.stateInfo = function (st) {
    var T = GP.T;
    return {on_sale: [T('On sale'), 'ok'], sold_out: [T('Sold out'), 'out'], upcoming: [T('On sale soon'), 'warn'], live: [T('Happening now'), 'hot'], past: [T('Ended'), ''], cancelled: [T('Cancelled'), 'hot'], draft: [T('Draft'), '']}[st] || [st, ''];
  };
  GP.statePill = function (st) { var i = GP.stateInfo(st); return h('span', {class: 'pill ' + i[1]}, i[0]); };

  /* poster: a colour field made from the event hue, always with light text on a dark gradient */
  GP.poster = function (c, opts) {
    opts = opts || {};
    var el = h('div', {class: 'poster', style: {background: GP.photo(c)}}, h('span', {class: 'cat'}, c.category), opts.noTitle ? null : h('b', null, c.title));
    if (opts.heart) {
      var hb = h('button', {class: 'heart' + (c.fav || GP.isSaved(c.id) ? ' on' : ''), type: 'button', 'aria-label': 'Save', onclick: function (e) {
        e.stopPropagation();
        /* The saved list is the visitor's, kept in this browser, so it works
           before a demo profile is picked and survives a reload. A picked
           profile's server copy is kept in step, best effort. */
        var on = GP.toggleSaved(c);
        c.fav = on; hb.classList.toggle('on', on);
        K.toast(on ? GP.T('Saved to your list') : GP.T('Removed from your list'));
        if (GP.cid()) GP.post('favorite', {event_id: c.id}).catch(function () {});
      }}, K.icon('heart', 16));
      el.appendChild(hb);
    }
    return el;
  };
  GP.ecard = function (c) {
    var st = GP.stateInfo(c.state);
    var urgent = c.state === 'on_sale' && c.total && c.left / c.total < 0.15;
    return h('article', {class: 'ecard', tabindex: '0', onclick: function () { GP.go('event/' + c.id); }, onkeydown: function (e) { if (e.key === 'Enter') GP.go('event/' + c.id); }},
      GP.poster(c, {heart: true}),
      h('div', {class: 'ebody'}, h('span', {class: 'when'}, GP.when(c.starts_at)), h('h3', null, c.title), h('span', {class: 'where'}, c.venue + ', ' + c.city),
        h('div', {class: 'foot2'}, c.state === 'sold_out' ? h('span', {class: 'pill out'}, st[0]) : h('span', {class: 'price'}, c.free ? GP.T('Free') : GP.T('From') + ' ' + GP.m0(c.from_price)),
          urgent ? h('span', {class: 'pill hot'}, GP.T('Selling fast')) : (c.state !== 'on_sale' && c.state !== 'sold_out' ? GP.statePill(c.state) : null),
          c.rating ? h('span', {class: 'stars'}, '\u2605 ' + c.rating) : null)));
  };
  GP.rail = function (title, list, more) {
    if (!list || !list.length) return null;
    return h('section', null, h('div', {class: 'sechead'}, h('h2', null, title), more ? h('a', {onclick: more}, GP.T('See all')) : null), h('div', {class: 'rail'}, list.map(GP.ecard)));
  };

  /* a tidy QR-like code: deterministic, with the three finder squares, so every ticket looks unique */
  GP.qr = function (code) {
    var n = 25, hsh = 2166136261, bits = [];
    for (var i = 0; i < code.length; i++) { hsh ^= code.charCodeAt(i); hsh = Math.imul(hsh, 16777619) >>> 0; }
    var seed = hsh;
    function rnd() { seed ^= seed << 13; seed >>>= 0; seed ^= seed >>> 17; seed ^= seed << 5; seed >>>= 0; return seed / 4294967296; }
    var svg = K.svg('svg', {viewBox: '0 0 ' + n + ' ' + n, role: 'img', 'aria-label': 'Ticket QR code ' + code, 'shape-rendering': 'crispEdges'});
    function finder(x, y) {
      svg.appendChild(K.svg('rect', {x: x, y: y, width: 7, height: 7, fill: '#1F262D'}));
      svg.appendChild(K.svg('rect', {x: x + 1, y: y + 1, width: 5, height: 5, fill: '#FFFFFF'}));
      svg.appendChild(K.svg('rect', {x: x + 2, y: y + 2, width: 3, height: 3, fill: '#1F262D'}));
    }
    for (var y = 0; y < n; y++) for (var x = 0; x < n; x++) {
      var inF = (x < 8 && y < 8) || (x > n - 9 && y < 8) || (x < 8 && y > n - 9);
      if (!inF && rnd() > 0.52) bits.push(K.svg('rect', {x: x, y: y, width: 1, height: 1, fill: '#1F262D'}));
    }
    bits.forEach(function (b) { svg.appendChild(b); });
    finder(0, 0); finder(n - 7, 0); finder(0, n - 7);
    return h('div', {class: 'qr'}, svg);
  };

  GP.empty = function (icon, title, text, action) {
    return h('div', {class: 'empty-state', style: {textAlign: 'center', padding: '40px 16px'}}, h('div', {style: {color: 'var(--muted)'}}, K.icon(icon, 44)), h('h3', null, title), h('p', {class: 'muted'}, text || ''), action || null);
  };
  GP.done = function (msg) { if (msg) K.toast(msg); GP.cache = {}; K.refresh(); };
  GP.chips = function (items, value, onPick) {
    var box = h('div', {class: 'chips'});
    items.forEach(function (it) {
      var b = h('button', {type: 'button', class: 'chip' + (String(it[0]) === String(value) ? ' on' : ''), onclick: function () { K.$$('button', box).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); onPick(it[0]); }}, it[1]);
      box.appendChild(b);
    });
    return box;
  };

  /* ------------------------------------------------------------ gate */
  GP.gate = function (root) {
    K.clear(root); document.body.classList.remove('org');
    var tools = h('div', {class: 'tools'}, K.langPicker(), K.themeButton());
    root.appendChild(h('div', {class: 'gate'}, h('div', {class: 'gate-in'},
      h('div', {class: 'brand'}, h('span', {class: 'logo'}, K.icon('ticket', 20)), 'Gatepass'),
      h('h1', null, 'Live events, one tap away'),
      h('p', {class: 'lead'}, 'Find a show, pick your exact seat, pay in seconds and walk in with a QR code. Or run your own events and scan guests at the door.'),
      h('div', {class: 'faces'},
        h('button', {class: 'face fan', type: 'button', onclick: function () { localStorage.setItem('gp_mode', 'fan'); GP.go('home'); }},
          K.icon('ticket', 34), h('h2', null, 'I want tickets'), h('p', null, 'Browse concerts, sports, comedy and theatre. Pick seats on the map, join waitlists and keep your tickets in one place.'),
          h('span', {class: 'go'}, 'Open the fan site', K.icon('chevr', 18))),
        h('button', {class: 'face orgf', type: 'button', onclick: function () { localStorage.setItem('gp_mode', 'org'); GP.go('o/dashboard'); }},
          K.icon('mega', 34), h('h2', null, 'I run events'), h('p', null, 'Create events, set ticket types and promo codes, track sales live, scan tickets at the door and see your payouts.'),
          h('span', {class: 'go'}, 'Open the organizer console', K.icon('chevr', 18)))),
      tools)));
    if (window.I18N) I18N.apply();
  };

  /* ------------------------------------------------------------ fan shell */
  var FAN_NAV = [['home', 'Discover'], ['browse', 'Browse all'], ['saved', 'Saved'], ['tickets', 'My tickets']];
  GP.fanShell = function (root) {
    K.clear(root); document.body.classList.remove('org');
    var search = h('input', {type: 'search', placeholder: 'Search artists, events and venues', 'aria-label': 'Search', onkeydown: function (e) {
      if (e.key === 'Enter') { GP.cache.q = search.value; GP.go('browse/' + encodeURIComponent(search.value)); } }});
    GP.fanSearch = search;
    var who = h('button', {class: 'who', type: 'button', title: 'Switch profile', onclick: GP.switchProfile}, K.avatar('?', 28), h('span', {id: 'who-name'}, ''));
    /* The basket lives in this browser, so the only way back to it is a link the
       visitor can see: without this the page is reachable once and then lost. */
    var nav = h('nav', {id: 'fnav'}, h('span', {id: 'basket-slot', style: {display: 'contents'}}),
      FAN_NAV.map(function (n) { return h('a', {href: '#/' + n[0], 'data-p': n[0]}, n[1]); }),
      h('a', {href: '#/gate', onclick: function () { localStorage.removeItem('gp_mode'); }}, 'Switch'));
    root.appendChild(h('header', {class: 'ftop no-print'}, h('div', {class: 'ftop-in'},
      h('a', {class: 'fbrand', href: '#/home'}, h('span', {class: 'logo'}, K.icon('ticket', 20)), 'Gatepass'),
      h('div', {class: 'fsearch'}, K.icon('search', 18), search), nav, K.langPicker(), K.themeButton(), who)));
    root.appendChild(h('div', {class: 'cats no-print'}, h('div', {class: 'cats-in', id: 'fcats'},
      [['', 'All events']].concat(GP.CATS.map(function (c) { return [c, c]; })).map(function (c) { return h('a', {href: c[0] ? '#/browse/~/' + c[0] : '#/browse', 'data-c': c[0]}, c[1]); }))));
    root.appendChild(h('main', {class: 'fmain', id: 'content'}));
    root.appendChild(h('footer', {class: 'foot no-print'}, 'Gatepass demo. This is where you choose seats: no ticket is held, sold or refundable here. The real system would hold your seats while you pay.'));
    GP.paintBasketNav();
    GP.loadWho();
  };
  /* The basket link is painted from the stored basket on every route, not once
     when the shell is built: the shell outlives a page transition, so a link
     drawn at build time went stale the moment the visitor picked a basket, and
     the way back to it vanished exactly where it was needed. */
  GP.paintBasketNav = function () {
    var slot = document.getElementById('basket-slot');
    if (!slot) return;
    K.clear(slot);
    var held = GP.store.get('basket', null);
    var count = held ? (held.seats || []).length + (held.types || []).reduce(function (a, t) { return a + (t.qty || 0); }, 0) : 0;
    if (held && held.token) slot.appendChild(h('a', {href: '#/checkout/' + held.token, 'data-p': 'checkout', class: 'gbasket-nav'}, GP.T('Basket') + (count ? ' (' + count + ')' : '')));
  };
  GP.loadWho = function () {
    /* No profile is picked until the visitor picks one. A fresh visitor is a
       guest, not somebody else's account with somebody else's tickets. */
    var el = document.getElementById('who-name'), b = K.$('.who');
    if (!localStorage.getItem('gp_cid')) {
      GP.me = null;
      if (el) el.textContent = GP.T('Guest');
      if (b) { var av0 = b.firstChild; if (av0) b.replaceChild(K.avatar('Guest', 28), av0); }
      return;
    }
    GP.get('customer', {}).then(function (c) {
      GP.me = c;
      if (el) el.textContent = c.name.split(' ')[0] + ' \u00B7 ' + c.points + ' ' + GP.T('pts');
      if (b) { var av = b.firstChild; if (av) b.replaceChild(K.avatar(c.name, 28), av); }
    }).catch(function () {});
  };
  GP.switchProfile = function () {
    GP.get('customers').then(function (list) {
      var m = K.modal('Who is buying?', h('div', {class: 'list'}, list.map(function (c) {
        return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { localStorage.setItem('gp_cid', c.id); m.close(); GP.loadWho(); GP.cache = {}; K.refresh(); K.toast(GP.T('Switched profile')); }},
          K.avatar(c.name, 36), h('div', {class: 'grow'}, h('b', null, c.name), h('small', null, c.city + ' \u00B7 ' + c.points + ' ' + GP.T('pts'))), c.id === GP.cid() ? K.badge(GP.T('Active'), 'ok') : null);
      })), null, {wide: false});
    }).catch(K.fail);
  };
  GP.markFan = function (page, cat) {
    K.$$('#fnav a').forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-p') === page); });
    K.$$('#fcats a').forEach(function (a) { a.classList.toggle('on', page === 'browse' && (a.getAttribute('data-c') || '') === (cat || '')); });
  };

  /* ------------------------------------------------------------ organizer shell */
  var ORG_NAV = [['dashboard', 'chart', 'Dashboard'], ['events', 'calendar', 'Events'], ['orders', 'tag', 'Orders'], ['promos', 'tag', 'Promo codes'], ['reports', 'list', 'Reports'], ['payouts', 'pay', 'Payouts'], ['venues', 'building', 'Venues'], ['team', 'users', 'Team'], ['activity', 'bell', 'Activity']];
  GP.orgShell = function (root) {
    K.clear(root); document.body.classList.add('org');
    var sb = h('aside', {class: 'osb no-print', id: 'osb'});
    GP.get('organizers').then(function (orgs) {
      var sel = h('select', {'aria-label': 'Organizer', onchange: function () { localStorage.setItem('gp_org', sel.value); GP.cache = {}; K.refresh(); }},
        orgs.map(function (o) { var op = h('option', {value: o.id}, o.name); if (o.id === GP.org()) op.selected = true; return op; }));
      K.clear(sb);
      sb.appendChild(h('div', {class: 'brandrow'}, h('span', {class: 'logo org'}, K.icon('ticket', 20)), 'Gatepass', h('small', {class: 'muted', style: {fontWeight: 600}}, 'Organizer')));
      sb.appendChild(h('div', {style: {padding: '0 6px 8px'}}, sel));
      sb.appendChild(h('a', {class: 'btn primary', href: '#/o/new', style: {margin: '4px 6px 10px', justifyContent: 'center'}, onclick: closeSb}, K.icon('plus', 16), 'Create event'));
      ORG_NAV.forEach(function (n) { sb.appendChild(h('a', {class: 'nav', href: '#/o/' + n[0], 'data-p': n[0], onclick: closeSb}, K.icon(n[1], 18), n[2])); });
      sb.appendChild(h('div', {class: 'sp'}));
      sb.appendChild(h('div', {class: 'sbtools'}, K.langPicker(), K.themeButton(), h('a', {class: 'icon-btn', href: '#/gate', title: 'Switch side', 'aria-label': 'Switch side', onclick: function () { localStorage.removeItem('gp_mode'); }}, K.icon('swap', 18))));
      GP.markOrg();
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
    function closeSb() { sb.classList.remove('open'); }
    root.appendChild(h('div', {class: 'obar no-print'}, h('button', {class: 'icon-btn', 'aria-label': 'Menu', type: 'button', onclick: function () { sb.classList.toggle('open'); }}, K.icon('menu', 22)), h('b', null, 'Gatepass Organizer')));
    root.appendChild(h('div', {class: 'oapp'}, sb, h('main', {class: 'omain', id: 'content'})));
  };
  GP.markOrg = function () {
    var p = GP.arg(1) || 'dashboard'; if (p === 'event' || p === 'checkin' || p === 'new') p = 'events';
    K.$$('#osb a.nav').forEach(function (a) { a.classList.toggle('on', a.getAttribute('data-p') === p); });
  };
})();
