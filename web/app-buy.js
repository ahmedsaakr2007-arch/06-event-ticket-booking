/* Gatepass web app, part 4: checkout with the 8 minute hold timer, promo codes and payment method. */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, T = GP.T;

  GP.PAGES.checkout = function (mount) {
    var token = GP.arg(1);
    K.loading(mount);
    GP.get('hold/info', {token: token}).then(function (info) { K.clear(mount); build(mount, info, token); if (window.I18N) I18N.apply(); }).catch(function (e) {
      K.clear(mount); mount.appendChild(GP.empty('alert', T('This cart is gone'), e.message, h('a', {class: 'btn primary', href: '#/home'}, T('Back to events'))));
    });
  };

  function build(mount, info, token) {
    var ev = info.event, left = info.seconds_left, promoCode = '', method = 'card', timerEl = h('b', null, '--:--'), sumBox = h('div');
    var name = K.input({value: GP.me ? GP.me.name : '', placeholder: 'Name on the tickets'}), mail = K.input({type: 'email', value: GP.me ? GP.me.email : '', placeholder: 'you@example.com'});
    var age = h('input', {type: 'checkbox'}), promo = K.input({placeholder: 'Promo code'}), presale = K.input({placeholder: 'Presale code (if you have one)'});
    var card = K.input({placeholder: '4242 4242 4242 4242', inputmode: 'numeric'}), exp = K.input({placeholder: 'MM/YY'}), cvc = K.input({placeholder: 'CVC'});
    var timerBox = h('div', {class: 'timer', role: 'timer'}, K.icon('clock', 20), h('span', null, T('We are holding your tickets for')), timerEl);
    var btn = h('button', {class: 'btn primary', type: 'button', style: {width: '100%', justifyContent: 'center', padding: '13px', fontSize: '16px'}, onclick: pay}, K.icon('check', 18), T('Pay now'));
    var seatsLine = info.items.map(function (i) { return i.seat_id ? i.section + ' ' + i.row_label + i.seat_no : i.qty + ' \u00D7 ' + i.type_name; }).join(', ');

    function paintTimer() {
      if (!document.body.contains(timerEl)) { clearInterval(iv); return; }
      var m = Math.floor(left / 60), s = left % 60;
      timerEl.textContent = (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
      timerBox.classList.toggle('low', left <= 90);
      if (left <= 0) { clearInterval(iv); btn.disabled = true; K.clear(timerBox); timerBox.classList.add('low'); timerBox.appendChild(h('span', null, T('Your hold expired after 8 minutes. Please choose your tickets again.')));
        timerBox.appendChild(h('a', {class: 'btn ghost sm', href: '#/event/' + ev.id}, T('Back to event'))); }
      left--;
    }
    var iv = setInterval(paintTimer, 1000); paintTimer();

    function drawSummary(q, err) {
      K.clear(sumBox);
      var r = function (a, b, cls) { return h('div', {class: 'sumrow ' + (cls || '')}, h('span', null, a), h('span', null, b)); };
      sumBox.appendChild(r(info.items.length + ' ' + T('items') + ' (' + q.tickets + ' ' + T('tickets') + ')', GP.m(q.subtotal)));
      sumBox.appendChild(r(T('Service fees'), GP.m(q.fees)));
      if (q.discount) sumBox.appendChild(r(T('Promo') + ' ' + q.promo, '-' + GP.m(q.discount)));
      sumBox.appendChild(r(T('Total'), GP.m(q.total), 'big'));
      if (err) sumBox.appendChild(h('p', {style: {color: 'var(--bad)', fontWeight: 700}}, err));
      if (window.I18N) I18N.apply();
    }
    drawSummary(info.quote, '');
    function applyPromo() {
      promoCode = promo.value.trim();
      GP.get('hold/info', {token: token, promo: promoCode}).then(function (r) { drawSummary(r.quote, r.quote.promo_error); if (r.quote.promo && !r.quote.promo_error) K.toast(T('Promo applied')); }).catch(K.fail);
    }
    function pay() {
      if (left <= 0) return;
      btn.disabled = true;
      GP.post('checkout', {token: token, name: name.value, email: mail.value, method: method, promo: promoCode, age_ok: age.checked, presale_code: presale.value}).then(function (o) {
        K.toast(T('Payment complete. Your tickets are ready.')); clearInterval(iv); GP.loadWho(); GP.go('order/' + o.code);
      }).catch(function (e) { btn.disabled = false; K.fail(e); });
    }
    var pm = h('div', {class: 'paym'}, [['card', T('Card')], ['wallet', T('Wallet')], ['bank', T('Bank')]].map(function (p) {
      var b = h('button', {type: 'button', class: p[0] === method ? 'on' : '', onclick: function () { method = p[0]; K.$$('button', pm).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); cardBox.hidden = p[0] !== 'card'; }}, p[1]); return b; }));
    var cardBox = h('div', {class: 'form-grid'}, K.field('Card number', card), K.field('Expiry', exp), K.field('CVC', cvc));
    var steps = h('div', {class: 'steps'}, h('span', {class: 'done'}, '1. ' + T('Tickets')), h('span', {class: 'on'}, '2. ' + T('Details and payment')), h('span', null, '3. ' + T('Confirmation')));
    mount.appendChild(h('div', {class: 'row no-print', style: {marginBottom: '10px'}}, h('a', {onclick: function () { GP.post('hold/release', {token: token}).then(function () { GP.go('event/' + ev.id); }).catch(function () { GP.go('event/' + ev.id); }); }}, '\u2039 ' + T('Cancel and go back'))));
    mount.appendChild(steps);
    mount.appendChild(timerBox);
    mount.appendChild(h('div', {class: 'cols-ev', style: {gridTemplateColumns: 'minmax(0, 1fr) 380px'}},
      h('div', {class: 'stack'},
        K.card(T('Who is going?'), h('div', {class: 'stack'}, K.field('Name', name), K.field('Email', mail, 'We send the tickets here.'),
          info.age_min ? h('label', {class: 'row', style: {gap: '8px', fontWeight: 700}}, age, T('Everyone in my group is') + ' ' + info.age_min + '+') : null,
          info.items.some(function (i) { return false; }) ? presale : null)),
        K.card(T('Payment'), h('div', {class: 'stack'}, pm, cardBox, h('p', {class: 'muted'}, T('This is a demo checkout. No real card is charged.'))))),
      h('aside', {class: 'sticky'}, K.card(ev.title, h('div', {class: 'stack'},
        h('div', {class: 'muted'}, GP.when(ev.starts_at) + ' \u00B7 ' + ev.venue), h('div', null, seatsLine),
        h('div', {class: 'row'}, promo, h('button', {class: 'btn ghost', type: 'button', onclick: applyPromo}, T('Apply'))),
        sumBox, btn)))));
  }
})();
