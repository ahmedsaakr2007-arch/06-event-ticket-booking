/* Gatepass web app, part 3: the event page with ticket types, the interactive seat map and the waitlist. */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, T = GP.T;
  var TIER = {A: '#7A3FC0', B: '#026CDF', C: '#1B7F4B', floor: '#C2540A'};
  var TIER_NAME = {A: 'Premium', B: 'Standard', C: 'Balcony', floor: 'Floor'};

  GP.PAGES.event = function (mount) {
    K.loading(mount);
    var id = parseInt(GP.arg(1), 10);
    GP.get('event', {id: id}).then(function (ev) { K.clear(mount); build(mount, ev); if (window.I18N) I18N.apply(); }).catch(K.fail);
  };

  function detail(icon, label, value) { return h('div', {class: 'item'}, K.icon(icon, 18), h('div', {class: 'grow'}, h('small', null, label), h('b', null, value))); }

  function build(mount, ev) {
    var qty = {}, seats = {}, presale = K.input({placeholder: 'Presale code'}), panelBody = h('div'), seatArea = h('div'), mapSelected = null;
    /* A visitor who comes back from the basket arrives with one already stored.
       The panel starts from that same record the basket page reads, so the seats,
       the money and the button below agree with what they picked instead of
       showing an empty event. */
    var heldBasket = GP.store.get('basket', null);
    if (heldBasket && heldBasket.event && String(heldBasket.event.id) === String(ev.id)) {
      (heldBasket.seats || []).forEach(function (s, i) { seats[s.id ? s.id : 'saved-' + i] = {label: s.label, price: s.price}; });
      (heldBasket.types || []).forEach(function (t) {
        var hit = ev.types.filter(function (x) { return (t.id && x.id === t.id) || x.name === t.name; })[0];
        if (hit && t.qty) qty[hit.id] = t.qty;
      });
    }
    var st = GP.stateInfo(ev.state);
    var hero = h('section', {class: 'ehero', style: {background: GP.photo(ev, 'hero')}}, h('div', {class: 'shade'}), h('div', {class: 'txt'},
      h('div', {class: 'row'}, h('span', {class: 'pill', style: {background: '#FFFFFF', color: '#1F262D'}}, ev.category), ev.state !== 'on_sale' ? h('span', {class: 'pill ' + st[1]}, st[0]) : null,
        ev.age_min ? h('span', {class: 'pill warn'}, ev.age_min + '+') : null),
      h('h1', null, ev.title), h('p', null, ev.subtitle),
      h('div', {class: 'meta'}, h('span', null, K.icon('calendar', 16), GP.dateLong(ev.starts_at)), h('span', null, K.icon('clock', 16), GP.time(ev.starts_at)), h('span', null, K.icon('pin', 16), ev.venue + ', ' + ev.city))));
    mount.appendChild(h('div', {class: 'row no-print', style: {marginBottom: '10px'}}, h('a', {href: '#/browse'}, '\u2039 ' + T('All events'))));
    mount.appendChild(GP.steps(1));
    mount.appendChild(hero);

    /* ---- left column */
    var left = h('div', {class: 'stack'});
    var vi = ev.venue_info || {}, org = ev.organizer_info || {};
    left.appendChild(K.card(T('About this event'), h('div', {class: 'stack'}, h('p', null, ev.description),
      h('div', {class: 'grid cols-2'}, detail('clock', T('Doors open'), ev.doors_at ? GP.time(ev.doors_at) : GP.time(ev.starts_at)), detail('pin', T('Venue'), (vi.name || '') + ', ' + (vi.address || '')),
        detail('users', T('Age'), ev.age_min ? ev.age_min + '+' : T('All ages')), detail('user', T('Presented by'), org.name || ''),
        detail('pay', T('Refunds'), ev.refundable ? T('Until') + ' ' + GP.when(ev.refund_until) : T('No refunds')), detail('tag', T('Fees'), T('10% + $1.50 per paid ticket'))))));
    if (ev.seating === 'reserved') left.appendChild(K.card(T('Choose your seats'), h('div', null, h('div', {class: 'tierkey', id: 'tierkey'}), h('div', {class: 'map-wrap', id: 'mapwrap'}), h('p', {class: 'muted', style: {fontSize: '12.5px', margin: '6px 0 0'}}, T('On a phone, swipe the map and the seat grid sideways to see the rest.')), seatArea)));
    var nrev = ev.reviews.length;
    left.appendChild(K.card(T('Reviews') + (nrev ? ' (' + nrev + ')' : ''), h('div', null,
      nrev ? h('p', {class: 'stars'}, '\u2605 ' + ev.rating + ' / 5') : h('p', {class: 'muted'}, T('No reviews yet.')),
      ev.reviews.map(function (r) { return h('div', {class: 'review'}, h('b', null, r.name || 'Guest'), ' ', h('span', {class: 'stars'}, '\u2605'.repeat(r.rating)), h('p', {style: {margin: '4px 0 0'}}, r.text)); }),
      ev.can_review ? h('button', {class: 'btn ghost', type: 'button', onclick: function () { reviewModal(ev); }}, T('Write a review')) : null)));
    if (ev.similar.length) left.appendChild(GP.rail(T('You might also like'), ev.similar));

    /* ---- right column: tickets */
    var right = h('aside', {class: 'sticky'}, K.card(T('Tickets'), panelBody));
    mount.appendChild(h('div', {class: 'cols-ev'}, left, right));

    function total() {
      var sub = 0, fees = 0, n = 0;
      ev.types.forEach(function (t) { var q = qty[t.id] || 0; sub += t.price * q; fees += t.fee * q; n += q; });
      Object.keys(seats).forEach(function (k) { var s = seats[k]; sub += s.price; fees += feeFor(s.price); n++; });
      return {sub: sub, fees: fees, n: n};
    }
    function feeFor(p) { return p <= 0 ? 0 : Math.min(Math.round(p * 0.10) + 150, Math.round(p * 0.25)); }

    function drawPanel() {
      K.clear(panelBody);
      var tot = total();
      var types = ev.types.filter(function (t) { return ev.seating === 'general' || !t.tier || t.tier === 'floor'; });
      if (ev.seating === 'reserved') panelBody.appendChild(h('p', {class: 'muted'}, T('Pick seats on the map, or choose a standing ticket below.')));
      types.forEach(function (t) { panelBody.appendChild(typeRow(t)); });
      var seatIds = Object.keys(seats);
      if (seatIds.length) {
        panelBody.appendChild(h('div', {class: 'stack', style: {marginTop: '10px'}}, h('b', null, T('Your seats')), seatIds.map(function (k) {
          var s = seats[k];
          return h('div', {class: 'sumrow'}, h('span', null, s.label), h('span', null, GP.m(s.price), ' ', h('button', {class: 'icon-btn', type: 'button', 'aria-label': 'Remove', onclick: function () { delete seats[k]; drawPanel(); markSeats(); }}, K.icon('x', 14))));
        })));
      }
      if (ev.presale) panelBody.appendChild(K.field(T('Presale code'), presale, T('Fan club members get early access.')));
      panelBody.appendChild(h('div', {class: 'totalbar'}, h('span', null, tot.n === 1 ? T('1 ticket') : tot.n + ' ' + T('tickets')), h('span', null, GP.m(tot.sub + tot.fees))));
      if (tot.n) panelBody.appendChild(h('small', {class: 'muted'}, T('Includes') + ' ' + GP.m(tot.fees) + ' ' + T('in fees')));
      var canBuy = ev.state === 'on_sale' || ev.state === 'live';
      var btn = h('button', {class: 'btn primary', type: 'button', style: {width: '100%', justifyContent: 'center', marginTop: '12px', padding: '12px'}, disabled: !tot.n || !canBuy, onclick: reserve}, K.icon('ticket', 18), canBuy ? T('Get tickets') : st[0]);
      panelBody.appendChild(btn);
      panelBody.appendChild(h('div', {class: 'row', style: {marginTop: '10px', justifyContent: 'space-between'}},
        h('button', {class: 'btn ghost sm', type: 'button', onclick: function () {
          /* Held in this browser, so a guest can save an event and it is still
             there after a reload; a picked profile's server copy follows. */
          var on = GP.toggleSaved(ev);
          K.toast(on ? T('Saved to your list') : T('Removed from your list'));
          if (GP.cid()) GP.post('favorite', {event_id: ev.id}).catch(function () {});
        }}, K.icon('heart', 14), T('Save')),
        ev.state === 'sold_out' || ev.types.some(function (t) { return t.status === 'sold_out'; }) ? h('button', {class: 'btn soft sm', type: 'button', onclick: function () { waitModal(ev); }}, T('Join waitlist') + (ev.waiting ? ' (' + ev.waiting + ')' : '')) : null));
      if (window.I18N) I18N.apply();
    }
    function typeRow(t) {
      var left = t.left, q = qty[t.id] || 0, ok = t.status === 'available' || t.status === 'presale';
      var stepper = ok ? h('div', {class: 'qty'}, h('button', {type: 'button', 'aria-label': 'Less', disabled: q <= 0, onclick: function () { qty[t.id] = Math.max(0, q - Math.max(1, 1)); drawPanel(); }}, '\u2212'),
        h('span', null, q), h('button', {type: 'button', 'aria-label': 'More', disabled: q >= t.max, onclick: function () { qty[t.id] = q + 1; drawPanel(); }}, '+')) :
        h('span', {class: 'pill ' + (t.status === 'sold_out' ? 'out' : 'warn')}, {sold_out: T('Sold out'), not_yet: T('Not yet on sale'), ended: T('Sales ended')}[t.status] || t.status);
      return h('div', {class: 'tt'}, h('div', null, h('b', null, t.name), h('small', null, t.description), left > 0 && left <= 20 ? h('small', {style: {color: 'var(--bad)', fontWeight: 700}}, left + ' ' + T('left')) : null,
        t.status === 'presale' ? h('small', null, T('Presale: code needed')) : null),
        h('div', {class: 'tp'}, t.price ? GP.m(t.price) : T('Free'), t.fee ? h('small', null, '+ ' + GP.m(t.fee) + ' ' + T('fee')) : null, stepper));
    }
    function reserve() {
      var items = ev.types.filter(function (t) { return qty[t.id]; }).map(function (t) { return {type_id: t.id, qty: qty[t.id]}; });
      var who = (document.getElementById('who-name') || {}).textContent || '';
      var shown = {
        event: {id: ev.id, title: ev.title, starts_at: ev.starts_at, venue: ev.venue},
        /* The fee and the profile travel with the basket, so the basket page can
           show the same money the event page quoted instead of a different story. */
        profile: who.trim(),
        seats: Object.keys(seats).map(function (k) { var st = seats[k]; return {id: isFinite(+k) ? +k : null, label: st.label, price: st.price, fee: feeFor(st.price)}; }),
        types: ev.types.filter(function (t) { return qty[t.id]; }).map(function (t) { return {id: t.id, name: t.name, qty: qty[t.id], price: t.price, fee: t.fee || 0}; })
      };
      GP.post('hold', {event_id: ev.id, items: items, seat_ids: Object.keys(seats).map(Number), presale_code: presale.value}).then(function (r) {
        shown.token = r.token;
        GP.store.set('basket', shown);
        GP.go('checkout/' + r.token);
      }).catch(function (e) { K.fail(e); GP.get('event', {id: ev.id}).then(function (n) { ev.types = n.types; drawPanel(); }); });
    }

    /* ---- seat map */
    function markSeats() { K.$$('.seat', seatArea).forEach(function (b) { b.classList.toggle('pick', !!seats[b.getAttribute('data-id')]); }); }
    function loadSeats(sec) {
      K.loading(seatArea);
      GP.get('seats', {event_id: ev.id, section_id: sec.id}).then(function (r) {
        K.clear(seatArea);
        var rows = {};
        r.seats.forEach(function (s) { (rows[s.row_label] = rows[s.row_label] || []).push(s); });
        var grid = h('div', {class: 'seatgrid'});
        Object.keys(rows).forEach(function (rl) {
          grid.appendChild(h('div', {class: 'srow'}, h('span', {class: 'rl'}, rl), rows[rl].map(function (s) {
            var cls = 'seat ' + (s.status === 'free' ? '' : s.status);
            var b = h('button', {type: 'button', class: cls + (seats[s.id] ? ' pick' : ''), 'data-id': s.id, title: sec.name + ' ' + rl + s.seat_no + ' \u00B7 ' + GP.m(s.price), 'aria-label': sec.name + ' row ' + rl + ' seat ' + s.seat_no + ' ' + s.status,
              disabled: s.status !== 'free', onclick: function () {
                if (seats[s.id]) delete seats[s.id];
                else { if (Object.keys(seats).length + Object.keys(qty).reduce(function (a, k) { return a + qty[k]; }, 0) >= 8) { K.toast(T('You can buy at most 8 tickets in one order.'), 'error'); return; } seats[s.id] = {label: sec.name + ' ' + rl + s.seat_no, price: s.price}; }
                b.classList.toggle('pick', !!seats[s.id]); drawPanel(); }}, String(s.seat_no));
            return b;
          })));
        });
        seatArea.appendChild(h('div', {class: 'row', style: {margin: '12px 0 6px', justifyContent: 'space-between'}}, h('h3', {style: {margin: 0}}, sec.name), h('span', {class: 'muted'}, T('Price from') + ' ' + GP.m(sec.low || r.seats[0] && r.seats[0].price))));
        seatArea.appendChild(h('div', {class: 'keys'}, h('span', null, h('i', {style: {background: 'var(--seat-free)'}}), T('Available')), h('span', null, h('i', {style: {background: 'var(--seat-pick)'}}), T('Selected')),
          h('span', null, h('i', {style: {background: 'var(--seat-held)'}}), T('Held by someone')), h('span', null, h('i', {style: {background: 'var(--seat-sold)'}}), T('Sold'))));
        seatArea.appendChild(grid);
        if (window.I18N) I18N.apply();
      }).catch(K.fail);
    }
    if (ev.seating === 'reserved') {
      GP.get('seatmap', {event_id: ev.id}).then(function (m) {
        var svg = K.svg('svg', {viewBox: '0 0 800 500', class: 'seatmap', role: 'group', 'aria-label': 'Seat map'});
        svg.appendChild(K.svg('rect', {x: 250, y: 12, width: 300, height: 44, rx: 8, class: 'stage'}));
        var t = K.svg('text', {x: 400, y: 40, class: 'stage-t'}); t.textContent = 'STAGE'; svg.appendChild(t);
        var tiers = {};
        m.sections.forEach(function (s) {
          if (s.kind === 'seated') tiers[s.tier] = 1;
          var off = s.kind === 'seated' ? s.free === 0 : false;
          var g = K.svg('g', {class: 'sec' + (off ? ' off' : ''), tabindex: off || s.kind !== 'seated' ? '-1' : '0', role: 'button', 'aria-label': s.name + ', ' + s.free + ' free'});
          g.appendChild(K.svg('rect', {x: s.x, y: s.y, width: s.w, height: s.h, rx: 10, fill: off ? '#6B7782' : s.kind === 'standing' ? 'url(#hatch)' : TIER[s.tier] || '#026CDF', opacity: s.kind === 'standing' ? 0.9 : 1}));
          var a = K.svg('text', {x: s.x + s.w / 2, y: s.y + s.h / 2 - 2, fill: '#FFFFFF'}); a.textContent = s.name; g.appendChild(a);
          var b = K.svg('text', {x: s.x + s.w / 2, y: s.y + s.h / 2 + 15, fill: '#FFFFFF', 'font-size': '11'}); b.textContent = s.kind === 'standing' ? 'Standing' : (s.free + ' left'); b.setAttribute('style', 'font-weight:600'); g.appendChild(b);
          if (s.kind === 'seated' && !off) {
            var pick = function () { K.$$('.sec', svg).forEach(function (x) { x.classList.remove('sel'); }); g.classList.add('sel'); mapSelected = s; loadSeats(s); };
            g.addEventListener('click', pick); g.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); } });
          }
          svg.appendChild(g);
        });
        var defs = K.svg('defs'); var pat = K.svg('pattern', {id: 'hatch', width: 10, height: 10, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)'});
        pat.appendChild(K.svg('rect', {width: 10, height: 10, fill: TIER.floor})); pat.appendChild(K.svg('rect', {width: 4, height: 10, fill: '#8F3C06'})); defs.appendChild(pat); svg.insertBefore(defs, svg.firstChild);
        K.$('#mapwrap').appendChild(svg);
        var tk = K.$('#tierkey');
        Object.keys(tiers).concat(m.sections.some(function (s) { return s.kind === 'standing'; }) ? ['floor'] : []).forEach(function (k) {
          var ty = ev.types.filter(function (x) { return x.tier === k; })[0];
          tk.appendChild(h('span', null, h('i', {style: {background: TIER[k]}}), (TIER_NAME[k] || k) + (ty ? ' ' + GP.m0(ty.price) : '')));
        });
        seatArea.appendChild(h('p', {class: 'muted'}, T('Select a section on the map to see its seats.')));
        if (window.I18N) I18N.apply();
      }).catch(K.fail);
    }
    drawPanel();
  }

  function waitModal(ev) {
    var mail = K.input({type: 'email', value: GP.me ? GP.me.email : '', placeholder: 'you@example.com'});
    var q = K.select([1, 2, 3, 4, 5, 6].map(function (n) { return [n, String(n)]; }), 2);
    var m = K.modal('Join the waitlist', h('div', {class: 'stack'}, h('p', {class: 'muted'}, T('We tell you the moment tickets come back. You are not charged.')), K.field('Email', mail), K.field('How many tickets', q)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Cancel')),
      h('button', {class: 'btn primary', onclick: function () { GP.post('waitlist/join', {event_id: ev.id, email: mail.value, qty: parseInt(q.value, 10)}).then(function (r) { m.close(); K.toast(T('You are number') + ' ' + r.position + ' ' + T('in line')); }).catch(K.fail); }}, T('Join'))]);
  }
  function reviewModal(ev) {
    var stars = K.select([5, 4, 3, 2, 1].map(function (n) { return [n, '\u2605'.repeat(n)]; }), 5), text = h('textarea', {rows: 4, placeholder: 'How was it?'});
    var m = K.modal('Write a review', h('div', {class: 'stack'}, K.field('Rating', stars), K.field('Your review', text)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Cancel')),
      h('button', {class: 'btn primary', onclick: function () { GP.post('review', {event_id: ev.id, rating: parseInt(stars.value, 10), text: text.value}).then(function () { m.close(); GP.done(T('Thanks for your review')); }).catch(K.fail); }}, T('Post review'))]);
  }
})();
