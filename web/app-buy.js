/* Gatepass web app, part 4: the basket. The demo is browse-only, so seat
   selection and this basket are the end of the flow: there is no checkout, no
   payment step and no hold timer, because the demo cannot keep a hold across
   requests and should not pretend to. */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, T = GP.T;

  GP.PAGES.checkout = function (mount) {
    var token = GP.arg(1);
    /* The browser holds what the visitor picked, so the basket is drawn from
       there first and the server is asked to add what only it knows (service
       fees, a promo). The demo server keeps a database per instance, so the
       basket can land on an instance that never saw it. */
    var stored = GP.store.get('basket', null);
    var fromBrowser = !!(stored && stored.event && stored.token === token);
    if (fromBrowser) buildFromStored(mount, stored, token); else K.loading(mount);
    GP.get('hold/info', {token: token}).then(function (info) {
      K.clear(mount); build(mount, info, token); if (window.I18N) I18N.apply();
    }).catch(function (e) {
      if (fromBrowser) return;
      K.clear(mount);
      mount.appendChild(GP.empty('alert', T('This basket is gone'), e.message, h('a', {class: 'btn primary', href: '#/home'}, T('Back to events'))));
    });
  };

  function buildFromStored(mount, s, token) {
    var lines = (s.seats || []).map(function (x) { return {label: x.label, qty: 1, price: x.price, fee: x.fee || 0}; })
      .concat((s.types || []).map(function (t) { return {label: t.qty + ' \u00D7 ' + t.name, qty: t.qty, price: t.price, fee: t.fee || 0}; }));
    var total = lines.reduce(function (a, l) { return a + l.price * l.qty; }, 0);
    var fees = lines.reduce(function (a, l) { return a + l.fee * l.qty; }, 0);
    var box = h('div', {class: 'stack'});
    lines.forEach(function (l) {
      box.appendChild(h('div', {class: 'sumrow'}, h('span', null, l.label), h('span', null, GP.m(l.price * l.qty))));
    });
    box.appendChild(h('div', {class: 'sumrow'}, h('span', null, T('Tickets')), h('span', null, GP.m(total))));
    box.appendChild(h('div', {class: 'sumrow'}, h('span', null, T('Service fee')), h('span', null, GP.m(fees))));
    box.appendChild(h('div', {class: 'sumrow big'}, h('span', null, T('Total')), h('span', null, GP.m(total + fees))));
    mount.appendChild(GP.title(T('Your basket'), T('Nothing is charged and no seat is held: this page ends at the basket.')));
    mount.appendChild(h('div', {class: 'cols-ev'},
      h('div', {class: 'stack'},
        K.card(T('Seats'), h('div', {class: 'stack'}, box,
          h('p', {class: 'muted'}, T('This is what you picked. It is kept in this browser, so it is still here after a reload. Nothing is reserved and nothing is charged.')),
          h('p', {class: 'demo-note'}, T('This is a demonstration build with sample data: the events, the seats and the prices are examples.')))),
        K.card(T('Price'), h('div', {class: 'stack'}, box,
          h('p', {class: 'muted'}, T('These are the prices and the service fee the event page quoted for this basket. Nothing is charged and no seat is held.')))),
        K.card(T('Whose basket'), h('p', {class: 'muted'}, s.profile
          ? T('This basket belongs to') + ' ' + s.profile + '. ' + T('It is kept in this browser, so it follows this device rather than the account.')
          : T('No demo profile is picked, so this basket is not tied to a member. Pick a profile from the header if you want one.')))),
      h('aside', {class: 'sticky'}, K.card(s.event.title, h('div', {class: 'stack'},
        h('div', {class: 'muted'}, GP.when(s.event.starts_at) + ' \u00B7 ' + s.event.venue),
        h('a', {class: 'btn primary', href: '#/event/' + s.event.id}, T('Choose different seats')),
        h('a', {class: 'btn ghost', href: '#/home'}, T('Discover more events')))))));
  }

  function build(mount, info, token) {
    var ev = info.event, promoCode = '', sumBox = h('div');
    var promo = K.input({placeholder: 'Promo code'});
    var seatsLine = info.items.map(function (i) {
      return i.seat_id ? i.section + ' ' + i.row_label + i.seat_no : i.qty + ' \u00D7 ' + i.type_name;
    }).join(', ');

    function row(a, b, cls) { return h('div', {class: 'sumrow ' + (cls || '')}, h('span', null, a), h('span', null, b)); }

    function drawSummary(q, err) {
      K.clear(sumBox);
      sumBox.appendChild(row((info.items.length === 1 ? T('1 item') : info.items.length + ' ' + T('items')) + ' (' + (q.tickets === 1 ? T('1 ticket') : q.tickets + ' ' + T('tickets')) + ')', GP.m(q.subtotal)));
      sumBox.appendChild(row(T('Service fees'), GP.m(q.fees)));
      if (q.discount) sumBox.appendChild(row(T('Promo') + ' ' + q.promo, '-' + GP.m(q.discount)));
      sumBox.appendChild(row(T('Total'), GP.m(q.total), 'big'));
      if (err) sumBox.appendChild(h('p', {style: {color: 'var(--bad)', fontWeight: 700}}, err));
      if (window.I18N) I18N.apply();
    }
    drawSummary(info.quote, '');

    function applyPromo() {
      promoCode = promo.value.trim();
      GP.get('hold/info', {token: token, promo: promoCode}).then(function (r) {
        drawSummary(r.quote, r.quote.promo_error);
        if (r.quote.promo && !r.quote.promo_error) K.toast(T('Promo applied'));
      }).catch(K.fail);
    }

    function back() {
      GP.post('hold/release', {token: token}).then(function () { GP.go('event/' + ev.id); })
        .catch(function () { GP.go('event/' + ev.id); });
    }

    mount.appendChild(h('div', {class: 'row no-print', style: {marginBottom: '10px'}},
      h('a', {onclick: back}, '\u2039 ' + T('Back to the event'))));
    mount.appendChild(GP.title(T('Your basket'), T('Nothing is charged and no seat is held: this page ends at the basket.')));
    mount.appendChild(h('div', {class: 'cols-ev'},
      h('div', {class: 'stack'},
        K.card(T('Seats'), h('div', {class: 'stack'}, h('div', null, seatsLine),
          h('p', {class: 'muted'}, T('Nothing is reserved and nothing is charged. This is a browse-only demo: choose your seats, see the price, and that is the end of the flow.')))),
        K.card(T('Price'), h('div', {class: 'stack'},
          h('div', {class: 'row'}, promo, h('button', {class: 'btn ghost', type: 'button', onclick: applyPromo}, T('Apply'))),
          sumBox)),
        K.card(T('Whose basket'), h('p', {class: 'muted'}, (function () {
          var held = GP.store.get('basket', null);
          var who = held && held.token === token ? (held.profile || '') : '';
          return who ? T('This basket belongs to') + ' ' + who + '. ' + T('It is kept in this browser, so it follows this device rather than the account.')
            : T('No demo profile is picked, so this basket is not tied to a member. Pick a profile from the header if you want one.');
        })()))),
      h('aside', {class: 'sticky'}, K.card(ev.title, h('div', {class: 'stack'},
        h('div', {class: 'muted'}, GP.when(ev.starts_at) + ' \u00B7 ' + ev.venue),
        h('a', {class: 'btn primary', href: '#/event/' + ev.id}, T('Choose different seats')),
        h('a', {class: 'btn ghost', href: '#/home'}, T('Discover more events')))))));
  }
})();
