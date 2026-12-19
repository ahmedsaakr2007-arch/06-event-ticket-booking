-- Gatepass: event ticketing (23 tables). Money is stored in whole cents.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS organizers (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, color TEXT DEFAULT '#F05537',
  verified INTEGER DEFAULT 1, payout_account TEXT DEFAULT '', about TEXT DEFAULT '');

CREATE TABLE IF NOT EXISTS team_members (
  id INTEGER PRIMARY KEY, organizer_id INTEGER NOT NULL REFERENCES organizers(id),
  name TEXT NOT NULL, email TEXT, role TEXT DEFAULT 'scanner');          -- owner, manager, scanner

CREATE TABLE IF NOT EXISTS venues (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, country TEXT DEFAULT '', address TEXT DEFAULT '',
  capacity INTEGER DEFAULT 0, layout TEXT DEFAULT 'hall', accent TEXT DEFAULT '#026CDF');

CREATE TABLE IF NOT EXISTS sections (
  id INTEGER PRIMARY KEY, venue_id INTEGER NOT NULL REFERENCES venues(id), name TEXT NOT NULL,
  rows_count INTEGER DEFAULT 0, seats_per_row INTEGER DEFAULT 0, tier TEXT DEFAULT 'B',     -- A, B, C, floor
  kind TEXT DEFAULT 'seated', x REAL DEFAULT 0, y REAL DEFAULT 0, w REAL DEFAULT 100, h REAL DEFAULT 60);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, organizer_id INTEGER NOT NULL REFERENCES organizers(id), venue_id INTEGER NOT NULL REFERENCES venues(id),
  title TEXT NOT NULL, subtitle TEXT DEFAULT '', category TEXT NOT NULL, description TEXT DEFAULT '',
  starts_at TEXT NOT NULL, ends_at TEXT DEFAULT '', doors_at TEXT DEFAULT '', status TEXT DEFAULT 'draft',   -- draft, on_sale, cancelled
  seating TEXT DEFAULT 'general', age_min INTEGER DEFAULT 0, hue INTEGER DEFAULT 210, featured INTEGER DEFAULT 0,
  presale_code TEXT DEFAULT '', sales_start TEXT DEFAULT '', sales_end TEXT DEFAULT '', refundable INTEGER DEFAULT 1,
  tags TEXT DEFAULT '', created_at TEXT DEFAULT '');

CREATE TABLE IF NOT EXISTS ticket_types (
  id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), name TEXT NOT NULL, description TEXT DEFAULT '',
  price INTEGER DEFAULT 0, quantity INTEGER DEFAULT 0, sold INTEGER DEFAULT 0, min_per_order INTEGER DEFAULT 1, max_per_order INTEGER DEFAULT 8,
  sale_start TEXT DEFAULT '', sale_end TEXT DEFAULT '', kind TEXT DEFAULT 'paid',            -- paid, free, vip, presale
  tier TEXT DEFAULT '', hidden INTEGER DEFAULT 0, sort INTEGER DEFAULT 0);

CREATE TABLE IF NOT EXISTS event_seats (
  id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), section_id INTEGER NOT NULL REFERENCES sections(id),
  row_label TEXT NOT NULL, seat_no INTEGER NOT NULL, price INTEGER DEFAULT 0, type_id INTEGER REFERENCES ticket_types(id),
  status TEXT DEFAULT 'free', hold_id INTEGER, ticket_id INTEGER);                          -- free, held, sold, blocked
CREATE INDEX IF NOT EXISTS ix_seats_event ON event_seats(event_id, section_id, status);

CREATE TABLE IF NOT EXISTS customers (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT DEFAULT '', city TEXT DEFAULT '',
  points INTEGER DEFAULT 0, marketing INTEGER DEFAULT 1, created_at TEXT DEFAULT '');

CREATE TABLE IF NOT EXISTS promos (
  id INTEGER PRIMARY KEY, event_id INTEGER REFERENCES events(id), organizer_id INTEGER REFERENCES organizers(id), code TEXT NOT NULL,
  kind TEXT DEFAULT 'percent', value INTEGER DEFAULT 10, max_uses INTEGER DEFAULT 0, used INTEGER DEFAULT 0,
  starts TEXT DEFAULT '', ends TEXT DEFAULT '', min_tickets INTEGER DEFAULT 1, type_id INTEGER, active INTEGER DEFAULT 1);

CREATE TABLE IF NOT EXISTS holds (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, token TEXT NOT NULL UNIQUE, event_id INTEGER NOT NULL REFERENCES events(id), customer_id INTEGER,
  expires_at TEXT NOT NULL, status TEXT DEFAULT 'active', created_at TEXT DEFAULT '');     -- active, expired, converted, released

CREATE TABLE IF NOT EXISTS hold_items (
  id INTEGER PRIMARY KEY, hold_id INTEGER NOT NULL REFERENCES holds(id), type_id INTEGER NOT NULL REFERENCES ticket_types(id),
  seat_id INTEGER, qty INTEGER DEFAULT 1, price INTEGER DEFAULT 0);

CREATE TABLE IF NOT EXISTS orders (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, event_id INTEGER NOT NULL REFERENCES events(id), customer_id INTEGER REFERENCES customers(id),
  buyer_name TEXT DEFAULT '', buyer_email TEXT DEFAULT '', status TEXT DEFAULT 'paid',   -- paid, refunded, part_refunded, cancelled
  subtotal INTEGER DEFAULT 0, fees INTEGER DEFAULT 0, discount INTEGER DEFAULT 0, total INTEGER DEFAULT 0, promo_id INTEGER,
  method TEXT DEFAULT 'card', created_at TEXT DEFAULT '', channel TEXT DEFAULT 'web');    -- web, door, comp

CREATE TABLE IF NOT EXISTS tickets (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), event_id INTEGER NOT NULL REFERENCES events(id),
  type_id INTEGER NOT NULL REFERENCES ticket_types(id), seat_id INTEGER, holder_name TEXT DEFAULT '', holder_email TEXT DEFAULT '',
  code TEXT NOT NULL UNIQUE, status TEXT DEFAULT 'valid', price INTEGER DEFAULT 0, fee INTEGER DEFAULT 0,       -- valid, used, refunded, void
  transferred INTEGER DEFAULT 0, checked_in_at TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS ix_tickets_event ON tickets(event_id, status);

CREATE TABLE IF NOT EXISTS waitlist (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), type_id INTEGER, customer_id INTEGER, email TEXT NOT NULL,
  qty INTEGER DEFAULT 1, status TEXT DEFAULT 'waiting', created_at TEXT DEFAULT '');       -- waiting, notified, converted

CREATE TABLE IF NOT EXISTS checkins (
  id INTEGER PRIMARY KEY, ticket_id INTEGER, event_id INTEGER NOT NULL, at TEXT NOT NULL, gate TEXT DEFAULT 'A', staff TEXT DEFAULT '', result TEXT DEFAULT 'ok');

CREATE TABLE IF NOT EXISTS transfers (
  id INTEGER PRIMARY KEY, ticket_id INTEGER NOT NULL REFERENCES tickets(id), from_email TEXT, to_email TEXT, to_name TEXT, at TEXT);

CREATE TABLE IF NOT EXISTS refunds (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id), amount INTEGER DEFAULT 0, fee_refunded INTEGER DEFAULT 0,
  reason TEXT DEFAULT '', at TEXT, by TEXT DEFAULT 'buyer');

CREATE TABLE IF NOT EXISTS reviews (
  owner TEXT NOT NULL DEFAULT '',
  id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id), customer_id INTEGER REFERENCES customers(id),
  rating INTEGER DEFAULT 5, text TEXT DEFAULT '', at TEXT);

CREATE TABLE IF NOT EXISTS favorites (
  owner TEXT NOT NULL DEFAULT '',
  customer_id INTEGER NOT NULL REFERENCES customers(id), event_id INTEGER NOT NULL REFERENCES events(id), PRIMARY KEY (customer_id, event_id));

CREATE TABLE IF NOT EXISTS payouts (
  id INTEGER PRIMARY KEY, organizer_id INTEGER NOT NULL REFERENCES organizers(id), event_id INTEGER REFERENCES events(id),
  gross INTEGER DEFAULT 0, platform_fee INTEGER DEFAULT 0, amount INTEGER DEFAULT 0, status TEXT DEFAULT 'scheduled', due TEXT, paid_at TEXT DEFAULT '');

CREATE TABLE IF NOT EXISTS activity_log (
  id INTEGER PRIMARY KEY, at TEXT, actor TEXT, action TEXT, detail TEXT DEFAULT '');

-- One customer per email per visitor.
CREATE UNIQUE INDEX IF NOT EXISTS ux_customers_email_owner ON customers(email, owner);
