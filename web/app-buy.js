/* Gatepass web app, part 4: the basket. The demo is browse-only, so seat
   selection and this basket are the end of the flow: there is no checkout, no
   payment step and no hold timer, because the demo cannot keep a hold across
   requests and should not pretend to. */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, T = GP.T;

  GP.PAGES.checkout = function (mount) {
    var token = GP.arg(1);
    K.loading(mount);
    GP.get('hold/info', {token: token}).then(function (info) {
      K.clear(mount); build(mount, info, token); if (window.I18N) I18N.apply();
    }).catch(function (e) {
      K.clear(mount);
      mount.appendChild(GP.empty('alert', T('This basket is gone'), e.message, h('a', {class: 'btn primary', href: '#/home'}, T('Back to events'))));
    });
  };

  function build(mount, info, token) {
    var ev = info.event, promoCode = '', sumBox = h('div');
    var promo = K.input({placeholder: 'Promo code'});
    var seatsLine = info.items.map(function (i) {
      return i.seat_id ? i.section + ' ' + i.row_label + i.seat_no : i.qty + ' \u00D7 ' + i.type_name;
    }).join(', ');

    function row(a, b, cls) { return h('div', {class: 'sumrow ' + (cls || '')}, h('span', null, a), h('span', null, b)); }

    function drawSummary(q, err) {
      K.clear(sumBox);
      sumBox.appendChild(row(info.items.length + ' ' + T('items') + ' (' + q.tickets + ' ' + T('tickets') + ')', GP.m(q.subtotal)));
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
    mount.appendChild(GP.title(T('Your basket'), T('This demo stops here: no checkout, no payment, no seats held.')));
    mount.appendChild(h('div', {class: 'cols-ev'},
      h('div', {class: 'stack'},
        K.card(T('Seats'), h('div', {class: 'stack'}, h('div', null, seatsLine),
          h('p', {class: 'muted'}, T('Nothing is reserved and nothing is charged. This is a browse-only demo: choose your seats, see the price, and that is the end of the flow.')))),
        K.card(T('Price'), h('div', {class: 'stack'},
          h('div', {class: 'row'}, promo, h('button', {class: 'btn ghost', type: 'button', onclick: applyPromo}, T('Apply'))),
          sumBox))),
      h('aside', {class: 'sticky'}, K.card(ev.title, h('div', {class: 'stack'},
        h('div', {class: 'muted'}, GP.when(ev.starts_at) + ' \u00B7 ' + ev.venue),
        h('a', {class: 'btn primary', href: '#/event/' + ev.id}, T('Choose different seats')),
        h('a', {class: 'btn ghost', href: '#/home'}, T('Discover more events')))))));
  }
})();
