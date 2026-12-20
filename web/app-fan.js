/* Gatepass web app, part 2: the fan site pages (discover, browse, saved, my tickets, order). */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, P = GP.PAGES, T = GP.T;

  /* ------------------------------------------------------------ home */
  P.home = function (mount) {
    K.loading(mount);
    GP.get('home').then(function (d) {
      K.clear(mount);
      if (d.hero.length) mount.appendChild(hero(d.hero));
      mount.appendChild(h('div', {class: 'sechead'}, h('h2', null, 'Browse by category')));
      mount.appendChild(h('div', {class: 'catgrid'}, d.categories.map(function (c) {
        return h('div', {class: 'cattile', style: {background: GP.grad(GP.catHue[c.name] || 210)}, role: 'link', tabindex: '0', onclick: function () { GP.go('browse/~/' + c.name); },
          onkeydown: function (e) { if (e.key === 'Enter') GP.go('browse/~/' + c.name); }}, h('span', null, c.name), h('small', null, c.count + ' ' + T(c.count === 1 ? 'event' : 'events')));
      })));
      [[T('Trending this week'), d.trending], [T('This weekend'), d.weekend], [d.city ? T('Near') + ' ' + d.city : T('Near you'), d.near], [T('Picked for you'), d.for_you], [T('Just added'), d.new], [T('Free events'), d.free]]
        .forEach(function (r) { var s = GP.rail(r[0], r[1], function () { GP.go('browse'); }); if (s) mount.appendChild(s); });
    }).catch(function (e) {
      /* A failed load must not leave the loading placeholders on screen forever. */
      K.clear(mount);
      mount.appendChild(GP.empty('alert', T('Could not load the events'), (e && e.message) || T('The demo server did not answer.'),
        h('button', {class: 'btn primary', type: 'button', onclick: function () { GP.cache = {}; K.refresh(); }}, T('Try again'))));
    });
  };

  function hero(list) {
    var i = 0, bg = h('div', {class: 'bg'}), txt = h('div', {class: 'txt'}), dots = h('div', {class: 'dots'});
    var el = h('section', {class: 'hero', 'aria-roledescription': 'carousel'}, bg, h('div', {class: 'shade'}), txt, dots);
    function show(n) {
      i = n; var c = list[n];
      bg.style.background = GP.grad(c.hue);
      K.clear(txt);
      txt.appendChild(h('span', {class: 'tag'}, c.category));
      txt.appendChild(h('h1', null, c.title)); txt.appendChild(h('p', null, c.subtitle + ' \u00B7 ' + GP.when(c.starts_at) + ' \u00B7 ' + c.venue + ', ' + c.city));
      txt.appendChild(h('div', {class: 'row'}, h('button', {class: 'btn primary', type: 'button', onclick: function () { GP.go('event/' + c.id); }}, K.icon('ticket', 18), c.state === 'sold_out' ? T('Join the waitlist') : T('Get tickets')),
        c.free ? null : h('span', {style: {color: '#FFFFFF', fontWeight: 800}}, T('From') + ' ' + GP.m0(c.from_price))));
      K.$$('button', dots).forEach(function (b, k) { b.classList.toggle('on', k === n); });
      if (window.I18N) I18N.apply();
    }
    list.forEach(function (c, k) { dots.appendChild(h('button', {type: 'button', 'aria-label': 'Slide ' + (k + 1), onclick: function () { show(k); }})); });
    show(0);
    var timer = setInterval(function () { if (!document.body.contains(el)) { clearInterval(timer); return; } show((i + 1) % list.length); }, 6500);
    return el;
  }

  /* ------------------------------------------------------------ browse */
  P.browse = function (mount) {
    var q = GP.arg(1) === '~' ? '' : GP.arg(1), cat = GP.arg(2);
    var f = {q: q, category: cat, city: '', start: '', end: '', max_price: '', sort: 'date', free: false};
    var out = h('div'), sum = h('p', {class: 'muted'});
    var qIn = K.input({type: 'search', value: q, placeholder: 'Event, artist or venue'});
    var city = K.select([['', T('Anywhere')]], '');
    var catSel = K.select([['', T('All categories')]].concat(GP.CATS.map(function (c) { return [c, c]; })), cat);
    var start = K.input({type: 'date'}), end = K.input({type: 'date'});
    var price = K.select([['', T('Any price')], ['2000', T('Up to $20')], ['5000', T('Up to $50')], ['10000', T('Up to $100')]], '');
    var sort = K.select([['date', T('Soonest')], ['price', T('Lowest price')], ['popular', T('Most popular')], ['rating', T('Top rated')]], 'date');
    var free = h('input', {type: 'checkbox'});
    function run() {
      f = {q: qIn.value, category: catSel.value, city: city.value, start: start.value, end: end.value, max_price: price.value, sort: sort.value, free: free.checked};
      K.loading(out);
      GP.get('search', f).then(function (r) {
        K.clear(out);
        sum.textContent = r.count + ' ' + T('events found');
        if (!r.count) { out.appendChild(GP.empty('search', T('No events match'), T('Try another date, city or category.'))); return; }
        out.appendChild(h('div', {class: 'egrid'}, r.events.map(GP.ecard)));
        if (window.I18N) I18N.apply();
      }).catch(K.fail);
    }
    GP.get('home').then(function (d) { d.cities.forEach(function (c) { city.appendChild(h('option', {value: c}, c)); }); });
    [qIn, city, catSel, start, end, price, sort, free].forEach(function (el) { el.addEventListener(el === qIn ? 'input' : 'change', el === qIn ? debounce(run) : run); });
    mount.appendChild(GP.title(cat || T('All events'), null, sum));
    mount.appendChild(h('div', {class: 'filters'}, K.field('Search', qIn), K.field('City', city), K.field('Category', catSel), K.field('From', start), K.field('To', end), K.field('Price', price), K.field('Sort', sort),
      h('label', {class: 'row', style: {gap: '6px', paddingBottom: '8px', fontWeight: 700}}, free, T('Free only'))));
    mount.appendChild(out);
    run();
  };
  function debounce(fn) { var t; return function () { clearTimeout(t); t = setTimeout(fn, 250); }; }

  /* ------------------------------------------------------------ saved and waitlist */
  P.saved = function (mount) {
    /* The saved list belongs to the visitor and is held in this browser: it
       works before a demo profile is picked, and it survives the demo server
       putting a request on an instance that never saw the heart. The server
       list is folded in as a copy when a profile is picked. */
    var mine = GP.savedList();
    K.loading(mount);
    Promise.all([GP.get('favorites').catch(function () { return []; }), GP.get('waitlist')]).then(function (r) {
      var seen = {}, all = mine.slice();
      all.forEach(function (c) { seen[c.id] = 1; });
      (r[0] || []).forEach(function (c) { if (!seen[c.id]) { seen[c.id] = 1; all.push(c); } });
      K.clear(mount);
      mount.appendChild(GP.title(T('Saved events'), T('Tap the heart on any event to keep it here.')));
      mount.appendChild(all.length ? h('div', {class: 'egrid'}, all.map(GP.ecard)) : GP.empty('heart', T('Nothing saved yet'), T('Browse events and tap the heart.'), h('a', {class: 'btn primary', href: '#/browse'}, T('Browse events'))));
      mount.appendChild(h('div', {class: 'sechead'}, h('h2', null, 'Your waitlists')));
      mount.appendChild(r[1].length ? K.card(null, h('div', {class: 'list'}, r[1].map(function (w) {
        return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { GP.go('event/' + w.event_id); }}, h('div', {class: 'grow'}, h('b', null, w.title), h('small', null, (w.qty === 1 ? T('1 ticket') : w.qty + ' ' + T('tickets')) + ' \u00B7 ' + GP.stamp(w.created_at))),
          K.badge(w.status === 'notified' ? T('Tickets are back') : w.status === 'converted' ? T('Bought') : T('Waiting'), w.status === 'notified' ? 'ok' : 'info'));
      }))) : h('p', {class: 'muted'}, T('You are not on any waitlist.')));
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ my tickets */
  function ticketCard(o, t) {
    var ev = o.event, dead = t.status !== 'valid';
    var seat = t.seat_id ? h('span', null, t.section + ' \u00B7 ' + T('Row') + ' ' + t.row_label + ' \u00B7 ' + T('Seat') + ' ' + t.seat_no) : h('span', null, t.type_name);
    return h('div', {class: 'eticket' + (dead ? ' dead' : '')},
      h('div', {class: 'tl'}, GP.poster(ev, {noTitle: true}),
        h('div', {class: 'info'}, h('h3', null, ev.title), h('span', {class: 'when', style: {color: 'var(--accent)', fontWeight: 800}}, GP.when(ev.starts_at)), h('span', {class: 'muted'}, ev.venue + ', ' + ev.city), seat,
          h('div', {class: 'row', style: {gap: '6px'}}, h('span', {class: 'muted'}, t.holder_name), t.status === 'valid' ? K.badge(T('Valid'), 'ok') : K.badge(t.status === 'used' ? T('Scanned') : T('Refunded'), t.status === 'used' ? 'info' : 'bad'),
            t.transferred ? K.badge(T('Transferred'), 'warn') : null),
          h('div', {class: 'row no-print', style: {gap: '6px', marginTop: '6px'}},
            h('button', {class: 'btn ghost sm', type: 'button', onclick: function () { GP.go('order/' + o.code); }}, T('Order')),
            t.status === 'valid' && !t.transferred && ev.state !== 'past' ? h('button', {class: 'btn ghost sm', type: 'button', onclick: function () { transferModal(t); }}, K.icon('swap', 14), T('Transfer')) : null))),
      h('div', {class: 'stub'}, GP.qr(t.code), h('code', null, t.code)));
  }
  function transferModal(t) {
    var name = K.input({placeholder: 'Full name'}), mail = K.input({type: 'email', placeholder: 'friend@example.com'});
    var m = K.modal('Transfer ticket', h('div', {class: 'stack'}, h('p', {class: 'muted'}, T('The new holder gets the ticket. A ticket can be transferred only once.')), K.field('New holder name', name), K.field('New holder email', mail)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Cancel')),
      h('button', {class: 'btn primary', onclick: function () { GP.post('transfer', {ticket: t.code, name: name.value, email: mail.value}).then(function () { m.close(); GP.done(T('Ticket transferred')); }).catch(K.fail); }}, T('Transfer'))]);
  }
  P.tickets = function (mount) {
    if (!localStorage.getItem('gp_cid')) {
      /* Browsing as a guest: show nothing that belongs to someone else. */
      mount.appendChild(GP.title(T('My tickets'), T('You are browsing as a guest.')));
      mount.appendChild(GP.empty('ticket', T('No profile picked'),
        T('This demo has no sign-in. Pick one of the demo profiles to see the tickets that profile holds.'),
        h('button', {class: 'btn primary', type: 'button', onclick: GP.switchProfile}, T('Choose a demo profile'))));
      return;
    }
    K.loading(mount);
    GP.get('my', {}).then(function (d) {
      K.clear(mount);
      var cust = d.customer || {};
      mount.appendChild(GP.title(T('My tickets'), cust.name ? cust.name + ' \u00B7 ' + cust.email : '', h('span', {class: 'pill ok'}, d.tickets + ' ' + T('valid tickets'))));
      var list = [];
      d.upcoming.forEach(function (o) { o.tickets.forEach(function (t) { list.push(ticketCard(o, t)); }); });
      mount.appendChild(h('div', {class: 'sechead'}, h('h2', null, 'Upcoming')));
      mount.appendChild(list.length ? h('div', {class: 'ticketlist'}, list.slice(0, 24)) : GP.empty('ticket', T('No upcoming tickets'), T('Find something to go to.'), h('a', {class: 'btn primary', href: '#/home'}, T('Discover events'))));
      if (d.received.length) {
        mount.appendChild(h('div', {class: 'sechead'}, h('h2', null, 'Sent to you')));
        mount.appendChild(h('div', {class: 'ticketlist'}, d.received.map(function (o) { return o.tickets.filter(function (t) { return t.transferred; }).map(function (t) { return ticketCard(o, t); }); }).reduce(function (a, b) { return a.concat(b); }, [])));
      }
      mount.appendChild(h('div', {class: 'sechead'}, h('h2', null, 'Past orders')));
      mount.appendChild(d.past.length ? K.card(null, K.table({cols: [
        {key: 'code', label: 'Order', render: function (r) { return h('b', null, r.code); }}, {key: 'title', label: 'Event', render: function (r) { return r.event.title; }},
        {key: 'created_at', label: 'Date', render: function (r) { return GP.dayMonth(r.event.starts_at); }}, {key: 'total', label: 'Total', align: 'right', render: function (r) { return GP.m(r.total); }},
        {key: 'status', label: 'Status', render: function (r) { return K.badge(r.status === 'paid' ? T('Paid') : r.status === 'refunded' ? T('Refunded') : T('Part refunded'), r.status === 'paid' ? 'ok' : 'warn'); }}],
        rows: d.past.map(function (o) { return Object.assign({}, o, {title: o.event.title}); }), onRow: function (r) { GP.go('order/' + r.code); }, pageSize: 6})) : h('p', {class: 'muted'}, T('No past orders yet.')));
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ order detail */
  P.order = function (mount) {
    K.loading(mount);
    GP.get('order', {code: GP.arg(1)}).then(function (o) {
      K.clear(mount);
      var ev = o.event, valid = o.tickets.filter(function (t) { return t.status === 'valid'; });
      mount.appendChild(GP.title(T('Order') + ' ' + o.code, ev.title + ' \u00B7 ' + GP.when(ev.starts_at), h('div', {class: 'row no-print'},
        h('button', {class: 'btn ghost', type: 'button', onclick: function () { window.print(); }}, K.icon('printer', 16), T('Print')),
        valid.length && o.refund_open ? h('button', {class: 'btn danger', type: 'button', onclick: function () { refundModal(o); }}, T('Request refund')) : null)));
      if (ev.state === 'cancelled') mount.appendChild(h('div', {class: 'timer low', style: {marginBottom: '14px'}}, K.icon('alert', 20), T('This event was cancelled. Every order was refunded in full.')));
      mount.appendChild(GP.steps(3));
      var sum = h('div', null,
        row(T('Tickets'), GP.m(o.subtotal)), row(T('Service fees'), GP.m(o.fees)), o.discount ? row(T('Promo') + (o.promo_code ? ' ' + o.promo_code : ''), '-' + GP.m(o.discount)) : null,
        h('div', {class: 'sumrow big'}, h('span', null, T('Total paid')), h('span', null, GP.m(o.total))),
        h('p', {class: 'muted'}, T('Paid with') + ' ' + o.method + ' \u00B7 ' + GP.stamp(o.created_at)),
        !o.refund_open && valid.length && ev.state !== 'cancelled' ? h('p', {class: 'muted'}, T('Refunds closed 48 hours before the event.')) : null);
      mount.appendChild(h('div', {class: 'grid cols-main'}, h('div', {class: 'ticketlist'}, o.tickets.map(function (t) { return ticketCard(o, t); })),
        h('div', {class: 'stack'}, K.card(T('Payment'), sum), o.refunds.length ? K.card(T('Refunds'), h('div', {class: 'list'}, o.refunds.map(function (r) {
          return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, GP.m(r.amount)), h('small', null, GP.stamp(r.at) + ' \u00B7 ' + (r.reason || ''))));
        }))) : null)));
    }).catch(K.fail);
  };
  function row(a, b) { return h('div', {class: 'sumrow'}, h('span', null, a), h('span', null, b)); }
  function refundModal(o) {
    var valid = o.tickets.filter(function (t) { return t.status === 'valid'; }), picks = {};
    valid.forEach(function (t) { picks[t.code] = true; });
    var reason = K.select([['Cannot attend', T('Cannot attend')], ['Double booked', T('Double booked')], ['Illness', T('Illness')], ['Other', T('Other')]], 'Cannot attend');
    var list = h('div', {class: 'stack'}, valid.map(function (t) {
      var cb = h('input', {type: 'checkbox', checked: true, onchange: function () { picks[t.code] = cb.checked; }});
      return h('label', {class: 'row', style: {gap: '8px'}}, cb, t.seat_id ? t.section + ' ' + t.row_label + t.seat_no : t.type_name, ' \u00B7 ', GP.m(t.price));
    }));
    var m = K.modal('Request refund', h('div', {class: 'stack'}, h('p', {class: 'muted'}, T('You get the ticket price back. The service fee is not refunded.')), list, K.field('Reason', reason)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Keep tickets')),
      h('button', {class: 'btn danger', onclick: function () {
        var chosen = Object.keys(picks).filter(function (k) { return picks[k]; });
        GP.post('refund', {code: o.code, tickets: chosen, reason: reason.value}).then(function () { m.close(); GP.done(T('Refund sent')); }).catch(K.fail); }}, T('Refund selected'))]);
  }
})();
