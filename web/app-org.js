/* Gatepass web app, part 5: organizer console (dashboard, events, event manager, event form, door check-in). */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, O = GP.ORG, T = GP.T;
  var CAT_COLORS = ['#F05537', '#3D64FF', '#1B7F4B', '#8E4EC6', '#E5A100', '#0E8FA3', '#C0392B', '#727484'];

  GP.statusBadge = function (state) {
    var m = {on_sale: ['ok', T('On sale')], sold_out: ['bad', T('Sold out')], upcoming: ['warn', T('Scheduled')], live: ['info', T('Live')], past: ['', T('Ended')], cancelled: ['bad', T('Cancelled')], draft: ['warn', T('Draft')]}[state] || ['', state];
    return K.badge(m[1], m[0]);
  };
  GP.progress = function (a, b, color) { return h('div', {class: 'progress', title: a + ' / ' + b}, h('i', {style: {width: Math.min(100, K.pct(a, b)) + '%', background: color || ''}})); };
  GP.barRows = function (rows, labelKey, valueKey, fmt, color) {
    var max = Math.max.apply(null, rows.map(function (r) { return r[valueKey]; }).concat([1]));
    return h('div', null, rows.map(function (r, i) {
      return h('div', {class: 'bar-row'}, h('span', {title: r[labelKey]}, r[labelKey]), h('div', {class: 'track'}, h('i', {style: {width: Math.max(2, r[valueKey] / max * 100) + '%', background: color || CAT_COLORS[i % CAT_COLORS.length]}})), h('b', null, fmt ? fmt(r[valueKey]) : GP.n(r[valueKey])));
    }));
  };

  /* ------------------------------------------------------------ dashboard */
  O.dashboard = function (mount) {
    K.loading(mount);
    GP.get('org/dashboard').then(function (d) {
      K.clear(mount);
      var k = d.kpis, delta = k.gross_prev ? Math.round((k.gross30 - k.gross_prev) / k.gross_prev * 100) : 0;
      mount.appendChild(GP.title(T('Dashboard'), T('Sales across all your events'), h('a', {class: 'btn primary', href: '#/o/new'}, K.icon('plus', 16), T('Create event'))));
      mount.appendChild(h('div', {class: 'kpis'},
        kpi(T('Sales, last 30 days'), GP.m0(k.gross30), k.gross_prev ? (delta >= 0 ? '\u25B2 ' : '\u25BC ') + Math.abs(delta) + '% ' + T('vs the 30 days before') : '', delta >= 0 ? 'up' : 'down', '#F05537'),
        kpi(T('Tickets sold, 30 days'), GP.n(k.tickets30), GP.n(k.orders30) + ' ' + T('orders'), '', '#3D64FF'),
        kpi(T('Upcoming events'), GP.n(k.upcoming), GP.n(k.sold_total) + ' / ' + GP.n(k.capacity_total) + ' ' + T('tickets sold'), '', '#1B7F4B'),
        kpi(T('Refunds, 30 days'), GP.m0(k.refunds30), '', '', '#8E4EC6')));
      var chart = K.line(d.series.map(function (s) { return {label: GP.dayMonth(s.day), value: Math.round(s.amount / 100)}; }));
      mount.appendChild(h('div', {class: 'grid cols-main'}, K.card(T('Daily sales'), chart),
        K.card(T('Needs your attention'), d.alerts.length ? h('div', null, d.alerts.map(function (a) { return h('div', {class: 'alert ' + a.kind, onclick: function () { if (a.event_id) GP.go('o/event/' + a.event_id); }}, K.icon(a.kind === 'hot' ? 'flame' : a.kind === 'slow' ? 'alert' : 'bell', 18), a.text); })) : h('p', {class: 'muted'}, T('All clear.')))));
      mount.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Top events by sales'), GP.barRows(d.top, 'title', 'gross', GP.m0)),
        K.card(T('Upcoming'), h('div', {class: 'list'}, d.upcoming.map(function (e) {
          return h('div', {class: 'item', style: {cursor: 'pointer'}, onclick: function () { GP.go('o/event/' + e.id); }}, h('div', {class: 'grow'}, h('b', null, e.title), h('small', null, GP.when(e.starts_at) + ' \u00B7 ' + e.venue), GP.progress(e.sold, e.capacity)), GP.statusBadge(e.state));
        })))));
      mount.appendChild(K.card(T('Recent orders'), K.table({cols: [{key: 'code', label: 'Order', render: function (r) { return h('b', null, r.code); }}, {key: 'buyer_name', label: 'Buyer'}, {key: 'title', label: 'Event'},
        {key: 'created_at', label: 'When', render: function (r) { return GP.stamp(r.created_at); }}, {key: 'total', label: 'Total', align: 'right', render: function (r) { return GP.m(r.total); }}],
        rows: d.recent, pageSize: 8, onRow: function (r) { GP.go('o/orders/' + r.code); }})));
    }).catch(K.fail);
  };
  function kpi(label, value, note, cls, color) { return h('div', {class: 'kpi', style: {'--kc': color}}, h('small', null, label), h('b', null, value), note ? h('em', {class: cls}, note) : null); }

  /* ------------------------------------------------------------ events list */
  O.events = function (mount) {
    var filter = '';
    var out = h('div');
    function load() {
      K.loading(out);
      GP.get('org/events', {status: filter}).then(function (rows) {
        K.clear(out);
        out.appendChild(K.card(null, K.table({search: true, pageSize: 10, onRow: function (r) { GP.go('o/event/' + r.id); }, cols: [
          {key: 'title', label: 'Event', render: function (r) { return h('div', {class: 'cell'}, h('b', null, r.title), h('small', null, r.category + ' \u00B7 ' + r.venue + ', ' + r.city)); }},
          {key: 'starts_at', label: 'Date', render: function (r) { return GP.when(r.starts_at); }},
          {key: 'sold', label: 'Sold', render: function (r) { return h('div', {style: {minWidth: '120px'}}, GP.n(r.sold) + ' / ' + GP.n(r.capacity), GP.progress(r.sold, r.capacity)); }},
          {key: 'gross', label: 'Gross', align: 'right', render: function (r) { return GP.m0(r.gross); }},
          {key: 'state', label: 'Status', render: function (r) { return GP.statusBadge(r.state); }}], rows: rows, empty: T('No events here yet.')})));
        if (window.I18N) I18N.apply();
      }).catch(K.fail);
    }
    mount.appendChild(GP.title(T('Events'), T('Everything you are selling'), h('a', {class: 'btn primary', href: '#/o/new'}, K.icon('plus', 16), T('Create event'))));
    mount.appendChild(GP.chips([['', T('All')], ['on_sale', T('On sale')], ['draft', T('Draft')], ['past', T('Past')], ['cancelled', T('Cancelled')]], '', function (v) { filter = v; load(); }));
    mount.appendChild(out); load();
  };

  /* ------------------------------------------------------------ event form */
  O.new = function (mount) { form(mount, null); };
  function form(mount, ev) {
    K.loading(mount);
    GP.get('org/venues').then(function (venues) {
      K.clear(mount);
      var e = ev || {title: '', subtitle: '', category: 'Music', description: '', venue_id: venues[0].id, starts_at: '', ends_at: '', doors_at: '', seating: 'general', age_min: 0, presale_code: '', refundable: 1, tags: ''};
      var f = {
        title: K.input({value: e.title, placeholder: 'Event name'}), subtitle: K.input({value: e.subtitle, placeholder: 'One line that sells it'}),
        category: K.select(GP.CATS.map(function (c) { return [c, c]; }), e.category), venue: K.select(venues.map(function (v) { return [v.id, v.name + ' (' + v.city + ')']; }), e.venue_id),
        start: K.input({type: 'datetime-local', value: (e.starts_at || '').slice(0, 16)}), end: K.input({type: 'datetime-local', value: (e.ends_at || '').slice(0, 16)}),
        doors: K.input({type: 'datetime-local', value: (e.doors_at || '').slice(0, 16)}), seating: K.select([['general', T('General admission')], ['reserved', T('Reserved seating (seat map)')]], e.seating),
        age: K.select([[0, T('All ages')], [12, '12+'], [16, '16+'], [18, '18+'], [21, '21+']], e.age_min), pre: K.input({value: e.presale_code, placeholder: 'For example FANCLUB26'}),
        tags: K.input({value: e.tags, placeholder: 'rock, live, outdoor'}), desc: h('textarea', {rows: 5, placeholder: 'Tell people what to expect'}, e.description),
        ref: h('input', {type: 'checkbox', checked: !!e.refundable})
      };
      if (ev && ev.seating) { f.seating.disabled = true; }
      var info = h('p', {class: 'muted'}, T('A venue hosts one event at a time. Seat maps are built from the venue sections.'));
      mount.appendChild(GP.title(ev ? T('Edit event') : T('Create event'), ev ? ev.title : T('Start with the basics. You add tickets next.')));
      mount.appendChild(h('div', {class: 'grid cols-main'}, K.card(T('Basics'), h('div', {class: 'stack'}, K.field('Title', f.title), K.field('Subtitle', f.subtitle), h('div', {class: 'form-grid'}, K.field('Category', f.category), K.field('Age limit', f.age)),
        K.field('Description', f.desc), K.field('Tags', f.tags))),
        K.card(T('Where and when'), h('div', {class: 'stack'}, K.field('Venue', f.venue), K.field('Seating', f.seating), info, h('div', {class: 'form-grid'}, K.field('Starts', f.start), K.field('Ends', f.end)), K.field('Doors open', f.doors),
          K.field('Presale code', f.pre, T('Optional. Needed for presale tickets.')), h('label', {class: 'row', style: {gap: '8px', fontWeight: 700}}, f.ref, T('Allow refunds until 48 hours before'))))));
      mount.appendChild(h('div', {class: 'row', style: {marginTop: '16px'}}, h('button', {class: 'btn primary', type: 'button', onclick: save}, ev ? T('Save changes') : T('Create draft')),
        h('a', {class: 'btn ghost', href: ev ? '#/o/event/' + ev.id : '#/o/events'}, T('Cancel'))));
      function save() {
        var body = {id: ev ? ev.id : undefined, title: f.title.value, subtitle: f.subtitle.value, category: f.category.value, venue_id: parseInt(f.venue.value, 10), starts_at: f.start.value, ends_at: f.end.value,
          doors_at: f.doors.value, seating: f.seating.value, age_min: parseInt(f.age.value, 10), presale_code: f.pre.value, tags: f.tags.value, description: f.desc.value, refundable: f.ref.checked};
        GP.post('org/event/save', body).then(function (r) { K.toast(T('Saved')); GP.go('o/event/' + r.id); }).catch(K.fail);
      }
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  }

  /* ------------------------------------------------------------ event manager */
  O.event = function (mount) {
    var id = parseInt(GP.arg(2), 10), tab = localStorage.getItem('gp_tab') || 'overview', body = h('div');
    K.loading(mount);
    GP.get('org/manage', {id: id}).then(function (ev) {
      K.clear(mount);
      var actions = h('div', {class: 'row no-print', style: {flexWrap: 'wrap'}},
        ev.status === 'draft' ? h('button', {class: 'btn primary', type: 'button', onclick: function () { GP.post('org/event/publish', {id: id, publish: true}).then(function () { GP.done(T('Event published')); }).catch(K.fail); }}, K.icon('rocket', 16), T('Publish')) : null,
        ev.status === 'on_sale' && ev.sold === 0 ? h('button', {class: 'btn ghost', type: 'button', onclick: function () { GP.post('org/event/publish', {id: id, publish: false}).then(function () { GP.done(T('Back to draft')); }).catch(K.fail); }}, T('Unpublish')) : null,
        ev.status !== 'draft' ? h('a', {class: 'btn ghost', href: '#/event/' + id, onclick: function () { localStorage.setItem('gp_mode', 'fan'); }}, K.icon('globe', 16), T('Public page')) : null,
        ev.status === 'on_sale' ? h('a', {class: 'btn soft', href: '#/o/checkin/' + id}, K.icon('scan', 16), T('Door check-in')) : null,
        h('a', {class: 'btn ghost', href: '#/o/edit/' + id}, K.icon('edit', 16), T('Edit')),
        h('button', {class: 'btn ghost', type: 'button', onclick: function () { GP.post('org/event/duplicate', {id: id}).then(function (r) { K.toast(T('Event duplicated')); GP.go('o/event/' + r.id); }).catch(K.fail); }}, K.icon('copy', 16), T('Duplicate')),
        ev.status === 'on_sale' ? h('button', {class: 'btn danger', type: 'button', onclick: function () { cancelModal(ev); }}, T('Cancel event')) : null);
      mount.appendChild(GP.title(ev.title, GP.when(ev.starts_at) + ' \u00B7 ' + ev.venue + ', ' + ev.city + ' \u00B7 ' + (ev.seating === 'reserved' ? T('Reserved seating') : T('General admission')), actions));
      mount.appendChild(h('div', {style: {marginBottom: '10px'}}, GP.statusBadge(ev.state)));
      var tabs = h('div', {class: 'tabs', role: 'tablist'});
      [['overview', T('Overview')], ['tickets', T('Tickets')], ['promos', T('Promo codes')], ['attendees', T('Attendees')], ['waitlist', T('Waitlist') + ' (' + ev.waitlist.filter(function (w) { return w.status === 'waiting'; }).length + ')']].forEach(function (t) {
        var b = h('button', {type: 'button', role: 'tab', class: t[0] === tab ? 'on' : '', onclick: function () { tab = t[0]; localStorage.setItem('gp_tab', tab); K.$$('button', tabs).forEach(function (x) { x.classList.remove('on'); }); b.classList.add('on'); draw(); }}, t[1]); tabs.appendChild(b); });
      mount.appendChild(tabs); mount.appendChild(body);
      function draw() { K.clear(body); ({overview: tOverview, tickets: tTickets, promos: tPromos, attendees: tAttendees, waitlist: tWaitlist})[tab](body, ev); if (window.I18N) I18N.apply(); }
      draw();
    }).catch(K.fail);
  };
  O.edit = function (mount) { K.loading(mount); GP.get('org/manage', {id: parseInt(GP.arg(2), 10)}).then(function (ev) { form(mount, ev); }).catch(K.fail); };

  function cancelModal(ev) {
    var reason = K.input({placeholder: 'Reason shown to buyers'});
    var m = K.modal('Cancel this event', h('div', {class: 'stack'}, h('p', null, T('Every buyer is refunded in full, including fees. This cannot be undone.')), K.field('Reason', reason)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Keep event')),
      h('button', {class: 'btn danger', onclick: function () { GP.post('org/event/cancel', {id: ev.id, reason: reason.value}).then(function (r) { m.close(); GP.done(r.refunded_orders + ' ' + T('orders refunded')); }).catch(K.fail); }}, T('Cancel and refund everyone'))]);
  }

  function tOverview(body, ev) {
    var ck = ev.checks;
    body.appendChild(h('div', {class: 'kpis'}, kpi(T('Tickets sold'), GP.n(ev.sold) + ' / ' + GP.n(ev.capacity), K.pct(ev.sold, ev.capacity) + '%', '', '#F05537'), kpi(T('Gross sales'), GP.m0(ev.gross), '', '', '#3D64FF'),
      kpi(T('Checked in'), GP.n(ev.checked_in), ev.sold ? K.pct(ev.checked_in, ev.sold) + '% ' + T('of sold') : '', '', '#1B7F4B'), kpi(T('Waitlist'), GP.n(ev.waitlist.filter(function (w) { return w.status === 'waiting'; }).length), '', '', '#8E4EC6')));
    body.appendChild(h('div', {class: 'grid cols-2'},
      K.card(T('Ready to publish?'), h('div', {class: 'checklist'}, ck.map(function (c) { return h('div', null, h('span', {class: 'ck' + (c.ok ? ' ok' : '')}, K.icon(c.ok ? 'check' : 'x', 12)), T(c.text)); }))),
      K.card(T('Details'), h('div', {class: 'stack'}, h('div', null, h('b', null, T('Starts') + ': '), GP.when(ev.starts_at)), h('div', null, h('b', null, T('Venue') + ': '), ev.venue_info.name + ', ' + ev.venue_info.address),
        h('div', null, h('b', null, T('Age') + ': '), ev.age_min ? ev.age_min + '+' : T('All ages')), h('div', null, h('b', null, T('Refunds') + ': '), ev.refundable ? T('Until 48 hours before') : T('None')),
        ev.presale_code ? h('div', null, h('b', null, T('Presale code') + ': '), h('code', null, ev.presale_code)) : null, h('p', {class: 'muted'}, ev.description)))));
    if (ev.types.length) body.appendChild(K.card(T('Sales by ticket type'), GP.barRows(ev.types.map(function (t) { return {name: t.name, sold: t.sold}; }), 'name', 'sold')));
  }

  function typeModal(ev, t) {
    var isNew = !t; t = t || {name: '', description: '', price: 0, quantity: 100, min_per_order: 1, max_per_order: 8, sale_start: '', sale_end: '', kind: 'paid', hidden: 0};
    var f = {name: K.input({value: t.name}), desc: K.input({value: t.description}), price: K.input({type: 'number', min: '0', step: '0.01', value: (t.price / 100).toFixed(2)}), qty: K.input({type: 'number', min: '1', value: t.quantity}),
      mn: K.input({type: 'number', min: '1', max: '8', value: t.min_per_order}), mx: K.input({type: 'number', min: '1', max: '8', value: t.max_per_order}),
      ss: K.input({type: 'datetime-local', value: (t.sale_start || '').slice(0, 16)}), se: K.input({type: 'datetime-local', value: (t.sale_end || '').slice(0, 16)}),
      kind: K.select([['paid', T('Paid')], ['free', T('Free')], ['vip', 'VIP'], ['presale', T('Presale')]], t.kind), hid: h('input', {type: 'checkbox', checked: !!t.hidden})};
    var m = K.modal(isNew ? 'Add ticket type' : 'Edit ticket type', h('div', {class: 'stack'}, K.field('Name', f.name), K.field('Description', f.desc), h('div', {class: 'form-grid'}, K.field('Kind', f.kind), K.field('Price (USD)', f.price), K.field('Quantity', f.qty)),
      h('div', {class: 'form-grid'}, K.field('Minimum per order', f.mn), K.field('Maximum per order', f.mx)), h('div', {class: 'form-grid'}, K.field('Sales start', f.ss), K.field('Sales end', f.se)),
      h('label', {class: 'row', style: {gap: '8px'}}, f.hid, T('Hide from the public page'))), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Cancel')),
      h('button', {class: 'btn primary', onclick: function () {
        GP.post('org/type/save', {id: t.id, event_id: ev.id, name: f.name.value, description: f.desc.value, price: Math.round(parseFloat(f.price.value || '0') * 100), quantity: parseInt(f.qty.value, 10), min_per_order: parseInt(f.mn.value, 10),
          max_per_order: parseInt(f.mx.value, 10), sale_start: f.ss.value, sale_end: f.se.value, kind: f.kind.value, hidden: f.hid.checked}).then(function () { m.close(); GP.done(T('Saved')); }).catch(K.fail); }}, T('Save'))]);
  }
  function tTickets(body, ev) {
    body.appendChild(h('div', {class: 'row', style: {marginBottom: '10px'}}, ev.seating === 'general' ? h('button', {class: 'btn primary', type: 'button', onclick: function () { typeModal(ev, null); }}, K.icon('plus', 16), T('Add ticket type')) : h('span', {class: 'muted'}, T('Seat map prices follow the venue sections. Edit a tier to change its price.')),
      ev.status !== 'draft' && ev.seating === 'general' ? h('button', {class: 'btn soft', type: 'button', onclick: function () { issueModal(ev); }}, K.icon('door', 16), T('Comp or door sale')) : null));
    body.appendChild(K.card(null, K.table({pageSize: 12, rows: ev.types, onRow: function (r) { typeModal(ev, r); }, cols: [
      {key: 'name', label: 'Ticket', render: function (r) { return h('div', {class: 'cell'}, h('b', null, r.name), h('small', null, r.description)); }},
      {key: 'price', label: 'Price', render: function (r) { return r.price ? GP.m(r.price) : T('Free'); }},
      {key: 'sold', label: 'Sold', render: function (r) { return h('div', {style: {minWidth: '110px'}}, r.sold + ' / ' + r.quantity, GP.progress(r.sold, r.quantity)); }},
      {key: 'revenue', label: 'Revenue', align: 'right', render: function (r) { return GP.m0(r.revenue); }},
      {key: 'status', label: 'Status', render: function (r) { return K.badge({available: T('On sale'), sold_out: T('Sold out'), not_yet: T('Scheduled'), ended: T('Ended'), presale: T('Presale'), hidden: T('Hidden')}[r.status] || r.status, r.status === 'available' ? 'ok' : r.status === 'sold_out' ? 'bad' : 'warn'); }},
      {key: 'x', label: '', noSort: true, render: function (r) { return r.sold || ev.seating === 'reserved' ? '' : h('button', {class: 'icon-btn', type: 'button', 'aria-label': 'Delete', onclick: function (e) { e.stopPropagation(); K.confirm('Delete ticket type', r.name, 'Delete', function () { GP.post('org/type/delete', {id: r.id}).then(function () { GP.done(); }).catch(K.fail); }, true); }}, K.icon('trash', 16)); }}]})));
  }
  function issueModal(ev) {
    var type = K.select(ev.types.map(function (t) { return [t.id, t.name + ' (' + (t.quantity - t.sold) + ' ' + T('left') + ')']; }), ev.types[0] && ev.types[0].id), name = K.input({placeholder: 'Guest name'}), mail = K.input({type: 'email', placeholder: 'guest@example.com'});
    var qty = K.input({type: 'number', min: '1', max: '8', value: '1'}), ch = K.select([['comp', T('Complimentary (free)')], ['door', T('Door sale (cash)')]], 'comp');
    var m = K.modal('Issue tickets', h('div', {class: 'stack'}, K.field('Type', ch), K.field('Ticket', type), K.field('Name', name), K.field('Email', mail), K.field('How many', qty)), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Cancel')),
      h('button', {class: 'btn primary', onclick: function () { GP.post('org/issue', {event_id: ev.id, type_id: parseInt(type.value, 10), name: name.value, email: mail.value, qty: parseInt(qty.value, 10), channel: ch.value}).then(function () { m.close(); GP.done(T('Tickets issued')); }).catch(K.fail); }}, T('Issue'))]);
  }
  function tPromos(body, ev) {
    body.appendChild(h('div', {class: 'row', style: {marginBottom: '10px'}}, h('button', {class: 'btn primary', type: 'button', onclick: function () { GP.promoModal(ev); }}, K.icon('plus', 16), T('Add promo code'))));
    body.appendChild(K.card(null, GP.promoTable(ev.promos)));
  }
  function tAttendees(body, ev) {
    var out = h('div'), q = '', st = '';
    var rows = [];
    function load() {
      GP.get('org/attendees', {event_id: ev.id, q: q, status: st}).then(function (r) {
        rows = r; K.clear(out);
        out.appendChild(K.card(null, K.table({pageSize: 12, rows: r, cols: [
          {key: 'holder_name', label: 'Guest', render: function (x) { return h('div', {class: 'cell'}, h('b', null, x.holder_name), h('small', null, x.holder_email)); }},
          {key: 'type_name', label: 'Ticket', render: function (x) { return x.row_label ? x.section + ' ' + x.row_label + x.seat_no : x.type_name; }}, {key: 'code', label: 'Code', render: function (x) { return h('code', null, x.code); }},
          {key: 'channel', label: 'Channel'}, {key: 'status', label: 'Status', render: function (x) { return K.badge({valid: T('Valid'), used: T('Checked in'), refunded: T('Refunded'), void: T('Void')}[x.status] || x.status, x.status === 'valid' ? 'ok' : x.status === 'used' ? 'info' : 'bad'); }}]})));
        if (window.I18N) I18N.apply();
      }).catch(K.fail);
    }
    var search = K.input({type: 'search', placeholder: 'Name, email or code'}), tm;
    search.addEventListener('input', function () { clearTimeout(tm); tm = setTimeout(function () { q = search.value; load(); }, 250); });
    body.appendChild(h('div', {class: 'row', style: {marginBottom: '10px', flexWrap: 'wrap'}}, search, GP.chips([['', T('All')], ['valid', T('Valid')], ['used', T('Checked in')], ['refunded', T('Refunded')]], '', function (v) { st = v; load(); }),
      h('button', {class: 'btn ghost', type: 'button', onclick: function () { K.csv('attendees-' + ev.id + '.csv', ['Name', 'Email', 'Ticket', 'Code', 'Status', 'Order'], rows.map(function (x) { return [x.holder_name, x.holder_email, x.type_name, x.code, x.status, x.order_code]; })); }}, K.icon('download', 16), T('Export CSV'))));
    body.appendChild(out); load();
  }
  function tWaitlist(body, ev) {
    body.appendChild(K.card(null, K.table({pageSize: 10, empty: T('Nobody is waiting.'), rows: ev.waitlist, cols: [{key: 'email', label: 'Email'}, {key: 'qty', label: 'Tickets'}, {key: 'created_at', label: 'Joined', render: function (r) { return GP.stamp(r.created_at); }},
      {key: 'status', label: 'Status', render: function (r) { return K.badge(r.status === 'waiting' ? T('Waiting') : r.status === 'notified' ? T('Notified') : T('Bought'), r.status === 'waiting' ? 'warn' : 'ok'); }}]})));
  }

  /* ------------------------------------------------------------ door check-in */
  O.checkin = function (mount) {
    var id = parseInt(GP.arg(2), 10) || 0;
    K.loading(mount);
    GP.get('org/events', {status: 'on_sale'}).then(function (events) {
      var pick = events.filter(function (e) { return e.state === 'on_sale' || e.state === 'live'; });
      if (!id && pick.length) id = pick[0].id;
      K.clear(mount);
      var sel = K.select(pick.map(function (e) { return [e.id, e.title + ' \u00B7 ' + GP.dayMonth(e.starts_at)]; }), id, {onchange: function () { location.hash = '#/o/checkin/' + sel.value; }});
      var gate = K.select([['A', 'Gate A'], ['B', 'Gate B'], ['C', 'Gate C']], 'A');
      var code = K.input({placeholder: 'SCAN OR TYPE TICKET CODE', autofocus: true, 'aria-label': 'Ticket code'});
      var res = h('div', {class: 'scanres'}, T('Ready to scan')), side = h('div');
      function stats(s) {
        K.clear(side);
        side.appendChild(K.card(T('Door progress'), h('div', {class: 'stack'}, h('b', {style: {fontSize: '30px'}}, s.used + ' / ' + s.total), h('div', {class: 'bigprog'}, h('i', {style: {width: K.pct(s.used, s.total) + '%'}})),
          h('div', {class: 'row'}, s.gates.map(function (g) { return K.badge('Gate ' + g.gate + ': ' + g.n, 'info'); }), s.issues ? K.badge(s.issues + ' ' + T('problem scans'), 'bad') : null))));
        side.appendChild(K.card(T('Recent scans'), h('div', {class: 'list'}, s.recent.map(function (r) {
          return h('div', {class: 'item'}, h('div', {class: 'grow'}, h('b', null, r.holder_name || T('Unknown ticket')), h('small', null, GP.time(r.at) + ' \u00B7 Gate ' + r.gate + ' \u00B7 ' + (r.code || ''))), K.badge(r.result === 'ok' ? T('Admitted') : r.result === 'duplicate' ? T('Duplicate') : T('Rejected'), r.result === 'ok' ? 'ok' : 'bad'));
        }))));
        if (window.I18N) I18N.apply();
      }
      function scan() {
        if (!code.value.trim() || !id) return;
        GP.post('org/checkin', {event_id: id, code: code.value, gate: gate.value}).then(function (r) {
          res.className = 'scanres ok'; K.clear(res); res.appendChild(h('div', null, K.icon('check', 36), h('div', null, T('Admitted') + ': ' + r.holder), h('small', null, r.seat ? r.seat.section + ' \u00B7 ' + r.seat.row_label + r.seat.seat_no : r.type)));
          stats(r.stats); code.value = ''; code.focus();
        }).catch(function (e) {
          res.className = 'scanres bad'; K.clear(res); res.appendChild(h('div', null, K.icon('alert', 36), h('div', null, e.message)));
          GP.get('org/checkin/stats', {event_id: id}).then(stats); code.select();
        });
      }
      code.addEventListener('keydown', function (e) { if (e.key === 'Enter') scan(); });
      mount.appendChild(GP.title(T('Door check-in'), T('Scan the QR code or type the ticket code and press Enter.')));
      if (!pick.length) { mount.appendChild(GP.empty('door', T('No events on sale'), T('Publish an event to scan tickets.'))); return; }
      mount.appendChild(h('div', {class: 'scan'}, h('div', {class: 'scanbox'}, K.field('Event', sel), K.field('Gate', gate), code, h('button', {class: 'btn primary', type: 'button', onclick: scan, style: {justifyContent: 'center', padding: '12px'}}, K.icon('scan', 18), T('Check in')), res,
        h('div', {class: 'row', style: {flexWrap: 'wrap'}}, h('small', {style: {color: '#B7C2CC'}}, T('Try a code from the Attendees tab. Scanning the same code twice is rejected.')))), side));
      GP.get('org/checkin/stats', {event_id: id}).then(stats);
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };
})();
