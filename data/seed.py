"""Demo data: 5 organizers, 8 venues, about 34 events, 45 customers and a few thousand tickets.

Everything is built relative to today, so the demo always has upcoming, selling, sold-out and past events.
"""

from __future__ import annotations

import random
import secrets
from datetime import datetime, timedelta

from data.database import Database
from logic.core import FEE_FLAT, FEE_PCT

ORGS = [
    ("Neon Pulse Live", "hello@neonpulse.example", "#F05537", "Club nights, tours and festivals across the region.", "EG29 0001 4420"),
    ("Courtside Sports Group", "tickets@courtside.example", "#3D64FF", "Basketball, tennis and combat sports.", "EG11 0023 8841"),
    ("Laugh Lounge Collective", "box@laughlounge.example", "#E5A100", "Stand-up and improv, five nights a week.", "AE07 0331 2290"),
    ("Stagecraft Theatre Co", "office@stagecraft.example", "#8E4EC6", "Plays, musicals and dance.", "GB29 NWBK 6016"),
    ("Summit Conferences", "team@summitconf.example", "#0E8FA3", "Conferences, workshops and meetups.", "DE89 3704 0044"),
]
VENUES = [  # name, city, country, address, layout, accent
    ("Aurora Arena", "Cairo", "Egypt", "12 Nile Corniche", "arena", "#026CDF"),
    ("Grand Meridian Theatre", "Alexandria", "Egypt", "4 Bibliotheca Street", "theatre", "#8E4EC6"),
    ("Nile Amphitheatre", "Cairo", "Egypt", "Zamalek Island Park", "amphitheatre", "#0E8FA3"),
    ("The Velvet Room", "Cairo", "Egypt", "28 Tahrir Square", "club", "#F05537"),
    ("Skyline Convention Hall", "Dubai", "UAE", "Level 3, Sheikh Zayed Road", "hall", "#3D64FF"),
    ("Riverside Park Stage", "London", "UK", "South Bank Gardens", "park", "#2E7D32"),
    ("Laugh Lounge", "Dubai", "UAE", "9 Marina Walk", "club", "#E5A100"),
    ("Kreuzwerk Hall", "Berlin", "Germany", "Oranienstrasse 40", "hall", "#C0392B"),
]
# venue index -> sections: name, rows, seats, tier, kind, x, y, w, h   (svg viewBox 0 0 800 520, stage at the top)
SECTIONS = {
    0: [("Floor", 20, 20, "floor", "standing", 290, 95, 220, 120), ("Premium Centre", 6, 14, "A", "seated", 300, 235, 200, 70), ("Lower West", 8, 10, "B", "seated", 110, 95, 150, 200),
        ("Lower East", 8, 10, "B", "seated", 540, 95, 150, 200), ("Balcony North", 8, 24, "C", "seated", 170, 335, 460, 90), ("Balcony West", 6, 12, "C", "seated", 40, 335, 110, 90),
        ("Balcony East", 6, 12, "C", "seated", 650, 335, 110, 90)],
    1: [("Orchestra", 10, 16, "A", "seated", 250, 95, 300, 130), ("Box Left", 3, 6, "A", "seated", 90, 100, 120, 70), ("Box Right", 3, 6, "A", "seated", 590, 100, 120, 70),
        ("Mezzanine", 8, 18, "B", "seated", 220, 250, 360, 100), ("Balcony", 6, 20, "C", "seated", 200, 375, 400, 80)],
    2: [("Front Terrace", 8, 14, "A", "seated", 240, 90, 320, 90), ("Terrace", 10, 18, "B", "seated", 200, 200, 400, 120), ("Lawn", 20, 25, "floor", "standing", 150, 340, 500, 120)],
}
CITIES = ["Cairo", "Alexandria", "Dubai", "London", "Berlin", "Cairo", "Cairo", "Alexandria"]
NAMES = ["Maya Hassan", "Omar Khaled", "Lina Farouk", "Youssef Adel", "Nora Said", "Karim Nabil", "Salma Rashad", "Tarek Mansour", "Hana Ibrahim", "Ali Gamal", "Dina Samir", "Hesham Fathy",
         "Rana Zaki", "Mostafa Aziz", "Yara Helmy", "Adam Wagdy", "Mariam Sherif", "Ziad Barakat", "Laila Moussa", "Sami Anwar", "Jana Kamel", "Fady Morcos", "Nadine Atef", "Hossam Lotfy",
         "Emma Clarke", "Liam Turner", "Sofia Rossi", "Jonas Weber", "Priya Nair", "Noah Evans", "Aisha Karim", "Daniel Reyes", "Zoe Parker", "Felix Braun", "Amira Tawfik", "Khaled Ragab",
         "Reem Saleh", "Bassem Yehia", "Farah Magdy", "Mina Gerges", "Heba Sobhy", "Walid Tantawy", "Ola Hegazy", "Sherif Badr", "Menna Allam"]
# title, subtitle, category, venue, organizer, days from today, hour, seating, price (cents), qty (general), tags, age, fill 0..1, flags
EVENTS = [
    ("Midnight Lanterns: Echoes World Tour", "Indie pop, one night only", "Music", 0, 0, 12, 20, "reserved", 0, 0, "pop,tour,live", 0, 0.82, "feat"),
    ("Desert Bloom Festival", "Three stages, sunset to sunrise", "Festival", 2, 0, 46, 16, "reserved", 0, 0, "festival,outdoor,electronic", 16, 0.55, "feat"),
    ("Nights at the Opera: La Traviata", "A full production in four acts", "Theatre", 1, 3, 20, 19, "reserved", 0, 0, "opera,classic", 0, 0.7, "feat"),
    ("Cairo Kings vs Delta Falcons", "League night, rivalry game", "Sports", 0, 1, 9, 19, "reserved", 0, 0, "basketball,league", 0, 0.9, "feat"),
    ("Stand-Up Saturdays: Ramy Fouad", "New hour, no filter", "Comedy", 6, 2, 5, 21, "general", 4500, 180, "standup,late", 16, 0.97, ""),
    ("Hidden Frequencies: Techno Warehouse", "Four rooms, six hours", "Music", 3, 0, 8, 23, "general", 3000, 350, "techno,club,late", 18, 0.74, ""),
    ("Product Summit 2027", "Two days of talks on building software", "Conference", 4, 4, 38, 9, "general", 24900, 600, "tech,networking", 0, 0.38, "feat"),
    ("Pottery for Beginners", "Hands-on workshop with a master potter", "Workshop", 3, 4, 6, 11, "general", 6500, 24, "craft,hands-on", 0, 1.0, ""),
    ("Symphony Under the Stars", "Orchestra and open-air picnic", "Music", 2, 3, 27, 20, "reserved", 0, 0, "orchestra,outdoor", 0, 0.46, ""),
    ("The Phantom Library", "A new play about memory and books", "Theatre", 1, 3, 14, 20, "reserved", 0, 0, "play,drama", 0, 0.52, ""),
    ("Comedy Night Dubai: International Showcase", "Five comics, one stage", "Comedy", 6, 2, 16, 20, "general", 5500, 160, "standup,showcase", 16, 0.61, ""),
    ("Tennis Open Cairo: Finals Day", "Semi-finals and final on centre court", "Sports", 0, 1, 33, 14, "reserved", 0, 0, "tennis,finals", 0, 0.35, ""),
    ("Kids Science Fair", "Experiments, robots and slime", "Family", 4, 4, 11, 10, "general", 1500, 400, "kids,family,science", 0, 0.58, ""),
    ("Aurora Electronic Night", "Headliners on the main stage", "Music", 0, 0, 19, 21, "reserved", 0, 0, "electronic,arena", 16, 0.66, ""),
    ("Berlin Underground Sessions", "Vinyl only. Phones in pouches.", "Music", 7, 0, 23, 22, "general", 2500, 300, "club,vinyl", 18, 0.43, ""),
    ("Riverside Summer Jazz", "Free afternoon of live jazz by the river", "Music", 5, 0, 17, 15, "general", 0, 800, "jazz,free,outdoor", 0, 0.7, ""),
    ("Women in Tech Meetup", "Talks, panels and a hiring fair", "Conference", 7, 4, 22, 18, "general", 0, 220, "tech,meetup,free", 0, 0.78, ""),
    ("Improv Olympics", "Teams compete live, audience votes", "Comedy", 3, 2, 3, 20, "general", 3500, 120, "improv,games", 0, 0.88, ""),
    ("Lanterns Fan Club Presale: Encore Show", "Added show. Fan club presale first.", "Music", 0, 0, 52, 20, "reserved", 0, 0, "pop,presale", 0, 0.1, "presale"),
    ("Hamlet, Reimagined", "A bold new staging of the classic", "Theatre", 1, 3, 31, 19, "reserved", 0, 0, "shakespeare,play", 12, 0.28, ""),
    ("Sunset Yoga and Sound Bath", "Mats, music and mint tea", "Workshop", 5, 4, 7, 18, "general", 3200, 60, "wellness,outdoor", 0, 0.9, ""),
    ("Street Food Carnival", "40 kitchens, live bands, family area", "Festival", 2, 0, 40, 13, "reserved", 0, 0, "food,family,festival", 0, 0.3, ""),
    ("Comedy Cellar Cairo: Open Mic Finals", "The best new comics of the year", "Comedy", 3, 2, 2, 20, "general", 2000, 90, "standup,open-mic", 0, 1.0, ""),
    ("AI in Healthcare Workshop", "Full-day hands-on workshop", "Workshop", 4, 4, 29, 9, "general", 18000, 80, "ai,health,workshop", 0, 0.22, ""),
    ("Winter Ballet Gala", "Selections from classic ballets", "Theatre", 1, 3, 44, 19, "reserved", 0, 0, "ballet,dance,gala", 0, 0.18, ""),
    ("Cairo Marathon Expo", "Race kit pickup, talks and gear stalls", "Sports", 4, 1, 25, 10, "general", 0, 1000, "running,expo,free", 0, 0.4, ""),
    ("Draft: Spring Showcase 2027", "In preparation", "Music", 3, 0, 80, 20, "general", 3500, 200, "draft", 0, 0.0, "draft"),
    ("Draft: Founders Dinner", "In preparation", "Conference", 7, 4, 70, 19, "general", 12000, 60, "draft", 0, 0.0, "draft"),
    ("Autumn Rock Revival", "Cancelled: lead singer is ill", "Music", 0, 0, 15, 20, "general", 5000, 300, "rock", 0, 0.5, "cancel"),
    # past events
    ("Neon Nights: Closing Party", "Season closer", "Music", 3, 0, -9, 22, "general", 3500, 320, "club,electronic", 18, 0.95, "past"),
    ("Comedy in the Round", "Five-night run, last night", "Comedy", 6, 2, -14, 20, "general", 4000, 160, "standup", 16, 0.92, "past"),
    ("Tech Leaders Forum", "One day, three tracks", "Conference", 4, 4, -21, 9, "general", 19900, 400, "tech,leaders", 0, 0.85, "past"),
    ("Opening Night: The Glass Menagerie", "A classic revival", "Theatre", 1, 3, -30, 19, "reserved", 0, 0, "play,classic", 0, 0.88, "past"),
    ("Lakeside Classic: Basketball Showdown", "Pre-season exhibition", "Sports", 0, 1, -38, 19, "reserved", 0, 0, "basketball", 0, 0.8, "past"),
    ("Autumn Sound Festival", "Two days in the park", "Festival", 5, 0, -52, 14, "general", 6500, 700, "festival,outdoor", 0, 0.9, "past"),
]
REVIEWS = ["Amazing night, the sound was perfect.", "Great show, a bit crowded at the bar.", "Worth every penny. Entry was fast.", "Loved it. We will be back next year.",
           "Good event, but the queue at the door was long.", "The staff were friendly and the seats had a great view.", "Fun evening. Wish it started on time.", "Top class, five stars."]


def seed(path: str) -> None:
    from logic.hub import GatepassHub

    rng = random.Random(42)
    db = Database(path)
    db.init_schema()
    hub = GatepassHub(db)
    con = db.connect()
    now = datetime.now().replace(second=0, microsecond=0)
    today = now.replace(hour=0, minute=0)

    def ts(d: datetime) -> str:
        return d.strftime("%Y-%m-%dT%H:%M")

    db.insert("meta", {"key": "schema", "value": "1"})
    for k, v in (("currency", "USD"), ("hold_minutes", "8"), ("buyer_fee", "10% + 1.50")):
        db.insert("settings", {"key": k, "value": v})
    for name, mail, color, about, acct in ORGS:
        oid = db.insert("organizers", {"name": name, "email": mail, "color": color, "about": about, "payout_account": acct})
        db.insert("team_members", {"organizer_id": oid, "name": "Owner", "email": mail, "role": "owner"})
        db.insert("team_members", {"organizer_id": oid, "name": rng.choice(NAMES), "email": f"door{oid}@example.com", "role": "scanner"})
        db.insert("team_members", {"organizer_id": oid, "name": rng.choice(NAMES), "email": f"mgr{oid}@example.com", "role": "manager"})
    venue_ids = []
    for i, (name, city, country, addr, layout, accent) in enumerate(VENUES):
        vid = db.insert("venues", {"name": name, "city": city, "country": country, "address": addr, "layout": layout, "accent": accent})
        venue_ids.append(vid)
        cap = 0
        for s in SECTIONS.get(i, []):
            db.insert("sections", {"venue_id": vid, "name": s[0], "rows_count": s[1], "seats_per_row": s[2], "tier": s[3], "kind": s[4], "x": s[5], "y": s[6], "w": s[7], "h": s[8]})
            cap += s[1] * s[2]
        db.run("UPDATE venues SET capacity = ? WHERE id = ?", [cap or [0, 0, 0, 600, 1200, 5000, 400, 900][i], vid])
    cust_ids = []
    for n, name in enumerate(NAMES):
        email = name.lower().replace(" ", ".") + "@example.com"
        cust_ids.append(db.insert("customers", {"name": name, "email": email, "phone": f"+20 10{rng.randint(10000000, 99999999)}", "city": CITIES[n % len(CITIES)],
                                                "created_at": ts(now - timedelta(days=rng.randint(40, 400)))}))

    # ---------------------------------------------------------------- events
    event_ids: list[int] = []
    for title, sub, cat, vi, oi, days, hour, seating, price, qty, tags, age, fill, flag in EVENTS:
        start = today + timedelta(days=days, hours=hour)
        draft = flag == "draft"
        eid = db.insert("events", {
            "organizer_id": oi + 1, "venue_id": venue_ids[vi], "title": title, "subtitle": sub, "category": cat,
            "description": f"{sub}. Doors open one hour before the show. Bring a photo ID. {title} is presented by {ORGS[oi][0]} at {VENUES[vi][0]}, {VENUES[vi][1]}.",
            "starts_at": ts(start), "ends_at": ts(start + timedelta(hours=3 if cat != "Conference" and cat != "Festival" else 8)), "doors_at": ts(start - timedelta(hours=1)),
            "status": "draft" if draft else "cancelled" if flag == "cancel" else "on_sale", "seating": seating, "age_min": age, "hue": (sum(map(ord, title)) * 7) % 360,
            "featured": 1 if flag == "feat" else 0, "presale_code": "FANCLUB26" if flag == "presale" else "", "refundable": 0 if "free" in tags and cat == "Music" else 1,
            "sales_start": "", "tags": tags, "created_at": ts(start - timedelta(days=60))})
        event_ids.append(eid)
        if seating == "reserved":
            hub._make_seats(eid, venue_ids[vi])
            if flag == "presale":
                pass
        else:
            types = [("General admission", "Standing, first come first served", price, qty if price else qty, "paid" if price else "free", 0)]
            if price:
                types = [("Early bird", "Limited, first buyers", round(price * 0.8), max(10, qty // 6), "paid", 0), ("General admission", "Standard entry", price, qty, "paid", 1),
                         ("VIP", "Priority entry and a free drink", round(price * 2.4), max(8, qty // 12), "vip", 2)]
                if cat == "Conference":
                    types[0] = ("Student", "Valid student ID required", round(price * 0.5), max(10, qty // 6), "paid", 0)
            for name, desc, p, q, kind, sort in types:
                db.insert("ticket_types", {"event_id": eid, "name": name, "description": desc, "price": p, "quantity": q, "kind": kind, "sort": sort, "max_per_order": 8 if p else 6})
        if flag == "presale":
            first = db.row("SELECT id FROM ticket_types WHERE event_id = ? ORDER BY sort LIMIT 1", [eid])
            if first:
                db.run("UPDATE ticket_types SET kind = 'presale' WHERE id = ?", [first["id"]])
        if flag == "cancel":
            pass
        if flag != "draft":
            pass

    # ---------------------------------------------------------------- orders
    promo_ids: dict[str, int] = {}
    for oid, code, kind, value, maxu, mint in ((1, "EARLY20", "percent", 20, 100, 1), (1, "LANTERN10", "percent", 10, 0, 2), (2, "COURTSIDE5", "amount", 500, 0, 1), (3, "LAUGHTWO", "percent", 15, 50, 2),
                                                (4, "STAGEFRIEND", "percent", 12, 0, 1), (5, "SUMMITEARLY", "percent", 25, 40, 1), (1, "EXPIRED5", "percent", 5, 10, 1)):
        ends = ts(now - timedelta(days=5)) if code == "EXPIRED5" else ts(now + timedelta(days=60))
        promo_ids[code] = db.insert("promos", {"organizer_id": oid, "code": code, "kind": kind, "value": value, "max_uses": maxu, "starts": "", "ends": ends, "min_tickets": mint, "active": 1})
    org_promos = {1: ["EARLY20", "LANTERN10"], 2: ["COURTSIDE5"], 3: ["LAUGHTWO"], 4: ["STAGEFRIEND"], 5: ["SUMMITEARLY"]}

    def mk_code(prefix: str, used: set[str]) -> str:
        while True:
            c = prefix + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(7))
            if c not in used:
                used.add(c)
                return c

    used_codes: set[str] = set()
    all_used_tickets: set[str] = set()
    for (title, sub, cat, vi, oi, days, hour, seating, price, qty, tags, age, fill, flag), eid in zip(EVENTS, event_ids):
        if flag == "draft":
            continue
        start = today + timedelta(days=days, hours=hour)
        types = db.rows("SELECT * FROM ticket_types WHERE event_id = ?", [eid])
        total_cap = sum(t["quantity"] for t in types)
        target = int(total_cap * fill)
        window_start = start - timedelta(days=45)
        window_end = min(now, start - timedelta(hours=2))
        span = max(1.0, (window_end - window_start).total_seconds())
        free_seats = db.rows("SELECT id, section_id, type_id, price FROM event_seats WHERE event_id = ? ORDER BY section_id, row_label, seat_no", [eid]) if seating == "reserved" else []
        by_section: dict[int, list[dict]] = {}
        for s in free_seats:
            by_section.setdefault(s["section_id"], []).append(s)
        sections = [k for k, v in by_section.items() if v]
        sold = 0
        guard = 0
        sold_by_type: dict[int, int] = {}
        order_rows = []
        while sold < target and guard < 4000:
            guard += 1
            n = min(rng.choice([1, 1, 2, 2, 2, 3, 4, 5]), max(1, target - sold))
            cust = rng.choice(cust_ids)
            pick: list[tuple[int, int | None, int]] = []   # type_id, seat_id, price
            if seating == "reserved":
                standing = [t for t in types if not db.value("SELECT 1 FROM event_seats WHERE type_id = ? LIMIT 1", [t["id"]], 0)]
                if standing and rng.random() < 0.3:
                    t = standing[0]
                    room = t["quantity"] - sold_by_type.get(t["id"], 0)
                    k = min(n, room)
                    pick = [(t["id"], None, t["price"])] * k
                else:
                    avail = [s for s in sections if len(by_section[s]) >= n]
                    if not avail:
                        break
                    sec = rng.choice(avail)
                    seats = by_section[sec]
                    start_i = rng.randrange(0, max(1, len(seats) - n + 1))
                    chosen = seats[start_i:start_i + n]
                    del seats[start_i:start_i + n]
                    pick = [(s["type_id"], s["id"], s["price"]) for s in chosen]
            else:
                opts = [t for t in types if t["quantity"] - sold_by_type.get(t["id"], 0) >= 1]
                if not opts:
                    break
                weights = [3 if t["name"] != "VIP" else 1 for t in opts]
                t = rng.choices(opts, weights)[0]
                k = min(n, t["quantity"] - sold_by_type.get(t["id"], 0))
                pick = [(t["id"], None, t["price"])] * k
            if not pick:
                continue
            for tid, _, _ in pick:
                sold_by_type[tid] = sold_by_type.get(tid, 0) + 1
            sold += len(pick)
            when = window_start + timedelta(seconds=span * (rng.random() ** 1.6))
            when = when.replace(second=0, microsecond=0)
            promo = None
            if rng.random() < 0.16 and price + (1 if seating == "reserved" else 0):
                promo = rng.choice(org_promos[oi + 1])
            order_rows.append((cust, pick, when, promo))
        order_rows.sort(key=lambda r: r[2])
        for cust, pick, when, promo in order_rows:
            c = db.row("SELECT name, email FROM customers WHERE id = ?", [cust]) or {}
            subtotal = sum(p for _, _, p in pick)
            fees = sum(0 if p <= 0 else min(round(p * FEE_PCT / 100) + FEE_FLAT, round(p * 0.25)) for _, _, p in pick)
            disc = 0
            if promo and subtotal:
                pr = db.row("SELECT * FROM promos WHERE code = ?", [promo]) or {}
                disc = round(subtotal * pr["value"] / 100) if pr["kind"] == "percent" else min(pr["value"], subtotal)
                db.run("UPDATE promos SET used = used + 1 WHERE code = ?", [promo])
            code = mk_code("GP-", used_codes)
            order_id = db.insert("orders", {"code": code, "event_id": eid, "customer_id": cust, "buyer_name": c["name"], "buyer_email": c["email"], "status": "paid", "subtotal": subtotal,
                                            "fees": fees, "discount": disc, "total": subtotal + fees - disc, "promo_id": promo_ids.get(promo) if promo else None,
                                            "method": rng.choice(["card", "card", "card", "wallet", "bank"]) if subtotal else "free", "created_at": ts(when) + ":00", "channel": "web"})
            for tid, seat_id, p in pick:
                fee = 0 if p <= 0 else min(round(p * FEE_PCT / 100) + FEE_FLAT, round(p * 0.25))
                status = "valid"
                checked = ""
                if flag == "past" and rng.random() < 0.9:
                    status = "used"
                    checked = ts(start - timedelta(minutes=rng.randint(5, 55))) + ":00"
                tk = db.insert("tickets", {"order_id": order_id, "event_id": eid, "type_id": tid, "seat_id": seat_id, "holder_name": c["name"], "holder_email": c["email"],
                                           "code": mk_code("T", all_used_tickets), "status": status, "price": p, "fee": fee, "checked_in_at": checked})
                if seat_id:
                    db.run("UPDATE event_seats SET status = 'sold', ticket_id = ? WHERE id = ?", [tk, seat_id])
                if status == "used":
                    db.insert("checkins", {"ticket_id": tk, "event_id": eid, "at": checked, "gate": rng.choice(["A", "A", "B", "C"]), "staff": "Door team", "result": "ok"})
        for tid, k in sold_by_type.items():
            db.run("UPDATE ticket_types SET sold = ? WHERE id = ?", [k, tid])

    # ---------------------------------------------------------------- refunds, transfers, waitlist, reviews, favorites
    ev_future = [e for (t, s_, c_, v_, o_, d, *_), e in zip(EVENTS, event_ids) if d > 3]
    victims = db.rows("SELECT o.id, o.code, o.subtotal, o.discount, o.event_id FROM orders o WHERE o.event_id IN (%s) AND o.subtotal > 0 ORDER BY o.id" % ",".join(str(e) for e in ev_future))
    for o in victims[::37][:18]:
        ev = db.row("SELECT status FROM events WHERE id = ?", [o["event_id"]]) or {}
        if ev.get("status") == "cancelled":
            continue
        first = db.row("SELECT * FROM tickets WHERE order_id = ? AND status = 'valid' LIMIT 1", [o["id"]])
        if not first:
            continue
        share = round(o["discount"] * first["price"] / o["subtotal"]) if o["subtotal"] else 0
        db.run("UPDATE tickets SET status = 'refunded' WHERE id = ?", [first["id"]])
        db.run("UPDATE ticket_types SET sold = MAX(0, sold - 1) WHERE id = ?", [first["type_id"]])
        if first["seat_id"]:
            db.run("UPDATE event_seats SET status = 'free', ticket_id = NULL WHERE id = ?", [first["seat_id"]])
        left = db.value("SELECT COUNT(*) FROM tickets WHERE order_id = ? AND status IN ('valid','used')", [o["id"]], 0)
        db.run("UPDATE orders SET status = ? WHERE id = ?", ["refunded" if left == 0 else "part_refunded", o["id"]])
        db.insert("refunds", {"order_id": o["id"], "amount": first["price"] - share, "fee_refunded": 0, "reason": rng.choice(["Cannot attend", "Double booked", "Illness"]), "at": ts(now - timedelta(days=rng.randint(1, 9))) + ":00", "by": "buyer"})
    # the cancelled event: every order refunded in full
    for (t, s_, c_, v_, o_, d, h_, se, p_, q_, tg, ag, fl, flag), eid in zip(EVENTS, event_ids):
        if flag != "cancel":
            continue
        for o in db.rows("SELECT * FROM orders WHERE event_id = ?", [eid]):
            db.run("UPDATE tickets SET status = 'refunded' WHERE order_id = ?", [o["id"]])
            db.run("UPDATE orders SET status = 'refunded' WHERE id = ?", [o["id"]])
            db.insert("refunds", {"order_id": o["id"], "amount": o["total"], "fee_refunded": o["fees"], "reason": "Event cancelled", "at": ts(now - timedelta(days=1)) + ":00", "by": "organizer"})
        db.run("UPDATE ticket_types SET sold = 0 WHERE event_id = ?", [eid])
    for tk in db.rows("SELECT t.id, t.holder_name, t.holder_email, t.code FROM tickets t JOIN events e ON e.id = t.event_id WHERE t.status = 'valid' AND e.starts_at > ? ORDER BY t.id", [ts(now)])[::97][:8]:
        to = rng.choice(NAMES)
        mail = to.lower().replace(" ", ".") + "@example.com"
        if mail == tk["holder_email"]:
            continue
        db.run("UPDATE tickets SET holder_name = ?, holder_email = ?, transferred = 1 WHERE id = ?", [to, mail, tk["id"]])
        db.insert("transfers", {"ticket_id": tk["id"], "from_email": tk["holder_email"], "to_email": mail, "to_name": to, "at": ts(now - timedelta(days=rng.randint(0, 5))) + ":00"})
    for ev in db.rows("SELECT id FROM events WHERE status = 'on_sale'"):
        left = db.value("SELECT SUM(quantity - sold) FROM ticket_types WHERE event_id = ? AND hidden = 0", [ev["id"]], 0)
        types = db.rows("SELECT * FROM ticket_types WHERE event_id = ?", [ev["id"]])
        if left <= 0 or any(t["sold"] >= t["quantity"] for t in types):
            for i in range(rng.randint(3, 7)):
                c = rng.choice(cust_ids)
                em = db.row("SELECT email FROM customers WHERE id = ?", [c])
                db.insert("waitlist", {"event_id": ev["id"], "type_id": None, "customer_id": c, "email": em["email"] if em else "x@example.com", "qty": rng.randint(1, 4),
                                       "status": "waiting", "created_at": ts(now - timedelta(hours=rng.randint(1, 100))) + ":00"})
    for r in db.rows("SELECT DISTINCT t.event_id, o.customer_id FROM tickets t JOIN orders o ON o.id = t.order_id JOIN events e ON e.id = t.event_id WHERE t.status = 'used' AND e.starts_at < ?", [ts(now)]):
        if rng.random() < 0.55:
            db.insert("reviews", {"event_id": r["event_id"], "customer_id": r["customer_id"], "rating": rng.choice([5, 5, 5, 4, 4, 3, 5, 4]), "text": rng.choice(REVIEWS), "at": ts(now - timedelta(days=rng.randint(1, 8))) + ":00"})
    for c in cust_ids[:20]:
        for e in rng.sample(event_ids[:26], 3):
            db.run("INSERT OR IGNORE INTO favorites (customer_id, event_id) VALUES (?, ?)", [c, e])
    for c in cust_ids:
        spent = db.value("SELECT SUM(total) FROM orders WHERE customer_id = ? AND status != 'refunded'", [c], 0)
        db.run("UPDATE customers SET points = ? WHERE id = ?", [spent // 100, c])
    for org in range(1, 6):
        hub.build_payouts(org)
    for i, a in enumerate(["Published Midnight Lanterns", "Added promo EARLY20", "Closed refunds for Hidden Frequencies", "Paid out Autumn Sound Festival", "Invited a door scanner"]):
        db.insert("activity_log", {"at": ts(now - timedelta(hours=6 * (i + 1))) + ":00", "actor": "organizer", "action": a, "detail": ""})
    con.commit()
    db.close()


if __name__ == "__main__":
    import os
    import sys

    target = sys.argv[1] if len(sys.argv) > 1 else "/tmp/gp_test.db"
    if os.path.exists(target):
        os.remove(target)
    seed(target)
    print("Seeded", target)
