/* Gatepass web app, part 6: organizer orders, promo codes, reports, payouts, venues, team and activity. */
(function () {
  'use strict';
  var h = K.h, GP = window.GP, O = GP.ORG, T = GP.T;

  /* ------------------------------------------------------------ orders */
  O.orders = function (mount) {
    var q = '', st = '', out = h('div'), only = GP.arg(2);
    function load() {
      K.loading(out);
      GP.get('org/orders', {q: only && !q ? only : q, status: st}).then(function (rows) {
        K.clear(out);
        out.appendChild(K.card(null, K.table({pageSize: 12, rows: rows, onRow: function (r) { orderModal(r.code); }, cols: [
          {key: 'code', label: 'Order', render: function (r) { return h('b', null, r.code); }}, {key: 'buyer_name', label: 'Buyer', render: function (r) { return h('div', {class: 'cell'}, h('b', null, r.buyer_name), h('small', null, r.buyer_email)); }},
          {key: 'title', label: 'Event'}, {key: 'tickets', label: 'Qty', align: 'right'}, {key: 'channel', label: 'Channel'}, {key: 'created_at', label: 'Date', render: function (r) { return GP.stamp(r.created_at); }},
          {key: 'total', label: 'Total', align: 'right', render: function (r) { return GP.m(r.total); }},
          {key: 'status', label: 'Status', render: function (r) { return K.badge({paid: T('Paid'), refunded: T('Refunded'), part_refunded: T('Part refunded')}[r.status] || r.status, r.status === 'paid' ? 'ok' : 'warn'); }}]})));
        if (window.I18N) I18N.apply();
        if (only) { only = ''; }
      }).catch(K.fail);
    }
    var search = K.input({type: 'search', value: only, placeholder: 'Name, email or order code'}), tm;
    search.addEventListener('input', function () { only = ''; clearTimeout(tm); tm = setTimeout(function () { q = search.value; load(); }, 250); });
    mount.appendChild(GP.title(T('Orders'), T('Every sale, comp and door ticket')));
    mount.appendChild(h('div', {class: 'row', style: {marginBottom: '10px', flexWrap: 'wrap'}}, search, GP.chips([['', T('All')], ['paid', T('Paid')], ['part_refunded', T('Part refunded')], ['refunded', T('Refunded')]], '', function (v) { st = v; load(); })));
    mount.appendChild(out); load();
  };
  function orderModal(code) {
    GP.get('order', {code: code}).then(function (o) {
      var valid = o.tickets.filter(function (t) { return t.status === 'valid'; });
      var body = h('div', {class: 'stack'}, h('div', null, h('b', null, o.buyer_name), ' \u00B7 ', o.buyer_email), h('div', {class: 'muted'}, o.event.title + ' \u00B7 ' + GP.stamp(o.created_at)),
        K.table({rows: o.tickets, pageSize: 10, cols: [{key: 'code', label: 'Ticket', render: function (t) { return h('code', null, t.code); }}, {key: 'type_name', label: 'Type', render: function (t) { return t.seat_id ? t.section + ' ' + t.row_label + t.seat_no : t.type_name; }},
          {key: 'price', label: 'Price', align: 'right', render: function (t) { return GP.m(t.price); }}, {key: 'status', label: 'Status', render: function (t) { return K.badge(t.status, t.status === 'valid' ? 'ok' : t.status === 'used' ? 'info' : 'bad'); }}]}),
        h('div', {class: 'sumrow big'}, h('span', null, T('Total')), h('span', null, GP.m(o.total))));
      var m = K.modal(T('Order') + ' ' + o.code, body, [h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Close')),
        valid.length && o.event.state !== 'past' ? h('button', {class: 'btn danger', onclick: function () { K.confirm('Refund the whole order', T('The buyer gets the ticket price and the fees back.'), 'Refund', function () { GP.post('org/refund', {code: o.code}).then(function () { m.close(); GP.done(T('Refunded')); }).catch(K.fail); }, true); }}, T('Refund order')) : null], {wide: true});
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  }

  /* ------------------------------------------------------------ promo codes */
  GP.promoTable = function (rows) {
    return K.table({pageSize: 10, rows: rows, empty: T('No promo codes yet.'), cols: [
      {key: 'code', label: 'Code', render: function (r) { return h('div', {class: 'cell'}, h('b', null, r.code), h('small', null, r.event_title || T('All my events'))); }},
      {key: 'value', label: 'Discount', render: function (r) { return r.kind === 'percent' ? r.value + '%' : GP.m(r.value); }},
      {key: 'used', label: 'Used', render: function (r) { return r.used + (r.max_uses ? ' / ' + r.max_uses : ''); }},
      {key: 'ends', label: 'Ends', render: function (r) { return r.ends ? GP.dayMonth(r.ends) : T('Never'); }},
      {key: 'saved', label: 'Given away', align: 'right', render: function (r) { return r.saved !== undefined ? GP.m0(r.saved) : ''; }},
      {key: 'active', label: 'Active', render: function (r) { var b = h('input', {type: 'checkbox', checked: !!r.active, 'aria-label': 'Active', onchange: function () { GP.post('org/promo/toggle', {id: r.id}).then(function () { K.toast(T('Updated')); }).catch(K.fail); }}); return b; }}]});
  };
  GP.promoModal = function (ev) {
    var code = K.input({placeholder: 'SUMMER20'}), kind = K.select([['percent', T('Percent off')], ['amount', T('Amount off (USD)')]], 'percent'), value = K.input({type: 'number', min: '1', value: '10'});
    var max = K.input({type: 'number', min: '0', value: '0'}), mint = K.input({type: 'number', min: '1', value: '1'}), ends = K.input({type: 'datetime-local'});
    var m = K.modal('New promo code', h('div', {class: 'stack'}, K.field('Code', code, T('Letters and digits only')), h('div', {class: 'form-grid'}, K.field('Type', kind), K.field('Value', value)), h('div', {class: 'form-grid'}, K.field('Maximum uses', max, '0 = no limit'), K.field('Minimum tickets', mint)),
      K.field('Ends', ends), h('p', {class: 'muted'}, ev ? T('This code works for') + ' ' + ev.title : T('This code works for all your events.'))), [
      h('button', {class: 'btn ghost', onclick: function () { m.close(); }}, T('Cancel')),
      h('button', {class: 'btn primary', onclick: function () {
        var v = parseInt(value.value, 10); if (kind.value === 'amount') v = v * 100;
        GP.post('org/promo/save', {code: code.value, kind: kind.value, value: v, max_uses: parseInt(max.value, 10), min_tickets: parseInt(mint.value, 10), ends: ends.value, event_id: ev ? ev.id : null}).then(function () { m.close(); GP.done(T('Promo code created')); }).catch(K.fail); }}, T('Create'))]);
  };
  O.promos = function (mount) {
    K.loading(mount);
    GP.get('org/promos').then(function (rows) {
      K.clear(mount);
      mount.appendChild(GP.title(T('Promo codes'), T('Discounts for fans, presales and partners'), h('button', {class: 'btn primary', type: 'button', onclick: function () { GP.promoModal(null); }}, K.icon('plus', 16), T('Add promo code'))));
      var used = rows.reduce(function (a, r) { return a + r.used; }, 0), saved = rows.reduce(function (a, r) { return a + r.saved; }, 0), rev = rows.reduce(function (a, r) { return a + r.revenue; }, 0);
      mount.appendChild(h('div', {class: 'kpis'}, kpi(T('Active codes'), rows.filter(function (r) { return r.active; }).length, '#F05537'), kpi(T('Times used'), used, '#3D64FF'), kpi(T('Revenue with a code'), GP.m0(rev), '#1B7F4B'), kpi(T('Discounts given'), GP.m0(saved), '#8E4EC6')));
      mount.appendChild(K.card(null, GP.promoTable(rows)));
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };
  function kpi(label, value, color) { return h('div', {class: 'kpi', style: {'--kc': color}}, h('small', null, label), h('b', null, value)); }

  /* ------------------------------------------------------------ reports */
  O.reports = function (mount) {
    K.loading(mount);
    GP.get('org/reports').then(function (r) {
      K.clear(mount);
      var t = r.totals;
      mount.appendChild(GP.title(T('Reports'), T('Where your sales come from'), h('button', {class: 'btn ghost', type: 'button', onclick: function () { window.print(); }}, K.icon('printer', 16), T('Print'))));
      mount.appendChild(h('div', {class: 'kpis'}, kpi(T('Net sales'), GP.m0(t.gross), '#F05537'), kpi(T('Tickets sold'), GP.n(t.tickets), '#3D64FF'), kpi(T('Refunded'), GP.m0(t.refunds), '#8E4EC6'), kpi(T('Buyer fees collected'), GP.m0(t.buyer_fees), '#1B7F4B')));
      mount.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Sales by month'), K.bars(r.by_month.map(function (x) { return {label: x.m.slice(5), value: Math.round(x.amount / 100)}; }))),
        K.card(T('Orders by hour of day'), K.bars(r.by_hour.map(function (x) { return {label: x.h, value: x.n, color: 'var(--accent)'}; })))));
      var palette = ['#F05537', '#3D64FF', '#1B7F4B', '#8E4EC6', '#E5A100', '#0E8FA3', '#C0392B', '#727484'];
      mount.appendChild(h('div', {class: 'grid cols-3'}, K.card(T('By category'), h('div', null, K.donut(r.by_category.map(function (x, i) { return {label: x.name, value: Math.round(x.amount / 100), color: palette[i % 8]}; }), {center: ''}),
        K.legend(r.by_category.map(function (x, i) { return {label: x.name, value: GP.m0(x.amount), color: palette[i % 8]}; })))),
        K.card(T('By sales channel'), GP.barRows(r.by_channel.map(function (x) { return {name: x.channel, amount: x.amount || 0}; }), 'name', 'amount', GP.m0)),
        K.card(T('Where buyers live'), GP.barRows(r.by_city, 'name', 'tickets'))));
      mount.appendChild(h('div', {class: 'grid cols-2'}, K.card(T('Top ticket types'), GP.barRows(r.by_type.map(function (x) { return {name: x.name, amount: x.amount}; }), 'name', 'amount', GP.m0)),
        K.card(T('Show-up rate of past events'), r.show_rate.length ? GP.barRows(r.show_rate.map(function (x) { return {name: x.title, rate: x.rate}; }), 'name', 'rate', function (v) { return v + '%'; }, '#1B7F4B') : h('p', {class: 'muted'}, T('No past events yet.')))));
      mount.appendChild(K.card(T('Events ranked by sales'), K.table({pageSize: 8, rows: r.events, onRow: function (e) { GP.go('o/event/' + e.id); }, cols: [{key: 'title', label: 'Event'}, {key: 'sold', label: 'Sold', align: 'right'}, {key: 'capacity', label: 'Capacity', align: 'right'},
        {key: 'gross', label: 'Net sales', align: 'right', render: function (e) { return GP.m0(e.gross); }}, {key: 'state', label: 'Status', render: function (e) { return GP.statusBadge(e.state); }}]}),
        h('button', {class: 'btn ghost sm', type: 'button', onclick: function () { K.csv('events-sales.csv', ['Event', 'Sold', 'Capacity', 'Net sales'], r.events.map(function (e) { return [e.title, e.sold, e.capacity, (e.gross / 100).toFixed(2)]; })); }}, K.icon('download', 14), T('Export CSV'))));
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ payouts */
  O.payouts = function (mount) {
    K.loading(mount);
    GP.get('org/payouts').then(function (p) {
      K.clear(mount);
      mount.appendChild(GP.title(T('Payouts'), T('Paid 3 days after each event. Platform fee: 5% + $0.30 per ticket.')));
      mount.appendChild(h('div', {class: 'kpis'}, kpi(T('Paid out'), GP.m0(p.paid), '#1B7F4B'), kpi(T('Scheduled'), GP.m0(p.scheduled), '#E5A100'), kpi(T('Bank account'), p.account || '-', '#3D64FF')));
      mount.appendChild(K.card(null, K.table({pageSize: 10, rows: p.rows, empty: T('No payouts yet.'), cols: [{key: 'title', label: 'Event'}, {key: 'due', label: 'Due', render: function (r) { return GP.dayMonth(r.due); }},
        {key: 'gross', label: 'Sales', align: 'right', render: function (r) { return GP.m(r.gross); }}, {key: 'platform_fee', label: 'Platform fee', align: 'right', render: function (r) { return '-' + GP.m(r.platform_fee); }},
        {key: 'amount', label: 'Payout', align: 'right', render: function (r) { return h('b', null, GP.m(r.amount)); }}, {key: 'status', label: 'Status', render: function (r) { return K.badge(r.status === 'paid' ? T('Paid') : T('Scheduled'), r.status === 'paid' ? 'ok' : 'warn'); }}]})));
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };

  /* ------------------------------------------------------------ venues, team, activity */
  O.venues = function (mount) {
    K.loading(mount);
    GP.get('org/venues').then(function (rows) {
      K.clear(mount);
      mount.appendChild(GP.title(T('Venues'), T('Rooms you can book. One event at a time per venue.')));
      mount.appendChild(h('div', {class: 'egrid'}, rows.map(function (v) {
        return K.card(v.name, h('div', {class: 'stack'}, h('div', {class: 'muted'}, v.address + ', ' + v.city + ', ' + v.country), h('div', {class: 'row', style: {flexWrap: 'wrap'}}, K.badge(v.layout, 'info'), K.badge(GP.n(v.capacity) + ' ' + T('capacity'), ''), v.sections ? K.badge(v.sections + ' ' + T('sections'), 'ok') : K.badge(T('General admission only'), 'warn')),
          h('div', null, h('b', null, v.upcoming), ' ', T('upcoming events'))), null, '');
      })));
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };
  O.team = function (mount) {
    K.loading(mount);
    GP.get('org/team').then(function (rows) {
      K.clear(mount);
      var name = K.input({placeholder: 'Full name'}), mail = K.input({type: 'email', placeholder: 'name@example.com'}), role = K.select([['scanner', T('Door scanner')], ['manager', T('Manager')]], 'scanner');
      mount.appendChild(GP.title(T('Team'), T('People who can scan tickets or manage events')));
      mount.appendChild(h('div', {class: 'grid cols-main'}, K.card(null, K.table({rows: rows, pageSize: 10, cols: [{key: 'name', label: 'Name', render: function (r) { return h('div', {class: 'row'}, K.avatar(r.name, 30), h('b', null, r.name)); }}, {key: 'email', label: 'Email'},
        {key: 'role', label: 'Role', render: function (r) { return K.badge({owner: T('Owner'), manager: T('Manager'), scanner: T('Door scanner')}[r.role], r.role === 'owner' ? 'ok' : 'info'); }}]})),
        K.card(T('Invite someone'), h('div', {class: 'stack'}, K.field('Name', name), K.field('Email', mail), K.field('Role', role), h('button', {class: 'btn primary', type: 'button', onclick: function () {
          GP.post('org/team/add', {name: name.value, email: mail.value, role: role.value}).then(function () { GP.done(T('Invitation sent')); }).catch(K.fail); }}, T('Invite'))))));
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };
  O.activity = function (mount) {
    K.loading(mount);
    GP.get('org/activity').then(function (rows) {
      K.clear(mount);
      mount.appendChild(GP.title(T('Activity'), T('The latest changes across the platform')));
      mount.appendChild(K.card(null, h('div', {class: 'list'}, rows.map(function (r) { return h('div', {class: 'item'}, h('span', {class: 'badge info'}, r.action), h('div', {class: 'grow'}, h('b', null, r.detail || r.action), h('small', null, r.actor + ' \u00B7 ' + GP.stamp(r.at)))); }))));
      if (window.I18N) I18N.apply();
    }).catch(K.fail);
  };
})();
