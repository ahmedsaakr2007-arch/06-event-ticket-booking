"""Organizer console: events, ticket types, promos, attendees, door check-in, orders, reports, payouts."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from logic.booking import Booking
from logic.core import CATEGORIES

TIER_PRICES = {"A": 14000, "B": 9500, "C": 6000, "floor": 11000}
TIER_NAMES = {"A": "Premium", "B": "Standard", "C": "Balcony", "floor": "Floor"}


class Organizer(Booking):
    # ------------------------------------------------------------ lists
    def organizers(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT id, name, color, verified FROM organizers ORDER BY id")

    def venues(self) -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT * FROM venues ORDER BY city, name")
        for v in rows:
            v["upcoming"] = self.db.value("SELECT COUNT(*) FROM events WHERE venue_id = ? AND status = 'on_sale' AND starts_at >= ?", [v["id"], self.now_s()], 0)
            v["sections"] = self.db.value("SELECT COUNT(*) FROM sections WHERE venue_id = ?", [v["id"]], 0)
        return rows

    def event_row(self, ev: dict[str, Any]) -> dict[str, Any]:
        sold = self.db.value("SELECT COUNT(*) FROM tickets WHERE event_id = ? AND status IN ('valid','used')", [ev["id"]], 0)
        cap = self.db.value("SELECT SUM(quantity) FROM ticket_types WHERE event_id = ?", [ev["id"]], 0)
        gross = self.db.value("SELECT SUM(total) FROM orders WHERE event_id = ? AND status != 'cancelled'", [ev["id"]], 0) - self.db.value("SELECT SUM(amount) FROM refunds WHERE order_id IN (SELECT id FROM orders WHERE event_id = ?)", [ev["id"]], 0)
        ven = self.db.row("SELECT name, city FROM venues WHERE id = ?", [ev["venue_id"]]) or {}
        return {"id": ev["id"], "title": ev["title"], "category": ev["category"], "starts_at": ev["starts_at"], "status": ev["status"], "state": self.event_state(ev), "hue": ev["hue"],
                "venue": ven.get("name", ""), "city": ven.get("city", ""), "sold": sold, "capacity": cap, "gross": gross, "seating": ev["seating"],
                "checked_in": self.db.value("SELECT COUNT(*) FROM tickets WHERE event_id = ? AND status = 'used'", [ev["id"]], 0)}

    def org_events(self, org_id: int, status: str = "") -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT * FROM events WHERE organizer_id = ? ORDER BY starts_at DESC", [org_id])
        out = [self.event_row(e) for e in rows]
        if status:
            out = [e for e in out if e["state"] == status or e["status"] == status]
        return out

    # ------------------------------------------------------------ dashboard
    def dashboard(self, org_id: int) -> dict[str, Any]:
        events = self.org_events(org_id)
        ids = [e["id"] for e in events]
        marks = ",".join("?" for _ in ids) or "0"
        today = self.now().date()
        series = []
        for i in range(29, -1, -1):
            d = (today - timedelta(days=i)).isoformat()
            row = self.db.row(f"SELECT COALESCE(SUM(total), 0) amt, COUNT(*) n FROM orders WHERE event_id IN ({marks}) AND substr(created_at, 1, 10) = ? AND status != 'cancelled'", [*ids, d]) or {}
            tk = self.db.value(f"SELECT COUNT(*) FROM tickets t JOIN orders o ON o.id = t.order_id WHERE t.event_id IN ({marks}) AND substr(o.created_at, 1, 10) = ?", [*ids, d], 0)
            series.append({"day": d, "amount": row.get("amt", 0), "orders": row.get("n", 0), "tickets": tk})
        last30 = sum(s["amount"] for s in series)
        prev30 = self.db.value(f"SELECT SUM(total) FROM orders WHERE event_id IN ({marks}) AND substr(created_at, 1, 10) < ? AND substr(created_at, 1, 10) >= ?",
                               [*ids, (today - timedelta(days=29)).isoformat(), (today - timedelta(days=59)).isoformat()], 0)
        upcoming = [e for e in events if e["state"] in ("on_sale", "sold_out", "upcoming", "live")]
        alerts = []
        for e in upcoming:
            if e["capacity"] and e["sold"] / e["capacity"] >= 0.9 and e["sold"] < e["capacity"]:
                alerts.append({"kind": "hot", "event_id": e["id"], "text": f"{e['title']} is {round(e['sold'] / e['capacity'] * 100)}% sold."})
            if e["capacity"] and e["sold"] / e["capacity"] < 0.25 and self.parse(e["starts_at"]) - self.now() < timedelta(days=14):
                alerts.append({"kind": "slow", "event_id": e["id"], "text": f"{e['title']} starts soon with only {e['sold']} tickets sold."})
        for e in events:
            if e["state"] == "draft":
                alerts.append({"kind": "draft", "event_id": e["id"], "text": f"{e['title']} is still a draft."})
        waiting = self.db.value(f"SELECT COUNT(*) FROM waitlist WHERE event_id IN ({marks}) AND status = 'waiting'", ids, 0)
        if waiting:
            alerts.append({"kind": "wait", "event_id": 0, "text": f"{waiting} people are on waitlists."})
        top = sorted(events, key=lambda e: e["gross"], reverse=True)[:5]
        recent = self.db.rows(f"SELECT code, buyer_name, total, created_at, status, event_id FROM orders WHERE event_id IN ({marks}) ORDER BY created_at DESC LIMIT 8", ids)
        titles = {e["id"]: e["title"] for e in events}
        for r in recent:
            r["title"] = titles.get(r["event_id"], "")
        return {"kpis": {"gross30": last30, "gross_prev": prev30, "tickets30": sum(s["tickets"] for s in series), "orders30": sum(s["orders"] for s in series),
                         "upcoming": len(upcoming), "sold_total": sum(e["sold"] for e in upcoming), "capacity_total": sum(e["capacity"] for e in upcoming),
                         "refunds30": self.db.value(f"SELECT SUM(amount) FROM refunds WHERE order_id IN (SELECT id FROM orders WHERE event_id IN ({marks})) AND substr(at, 1, 10) >= ?", [*ids, (today - timedelta(days=29)).isoformat()], 0)},
                "series": series, "alerts": alerts, "top": top, "recent": recent, "upcoming": upcoming[:6]}

    # ------------------------------------------------------------ event editing
    def manage(self, event_id: int) -> dict[str, Any]:
        ev = self.get_event(event_id)
        row = self.event_row(ev)
        types = self.db.rows("SELECT * FROM ticket_types WHERE event_id = ? ORDER BY sort, price", [event_id])
        for t in types:
            t["status"] = self.type_status(t, ev)
            t["revenue"] = self.db.value("SELECT SUM(price) FROM tickets WHERE type_id = ? AND status IN ('valid','used')", [t["id"]], 0)
        promos = self.db.rows("SELECT * FROM promos WHERE event_id = ? OR (event_id IS NULL AND organizer_id = ?) ORDER BY id", [event_id, ev["organizer_id"]])
        waiting = self.db.rows("SELECT * FROM waitlist WHERE event_id = ? ORDER BY id", [event_id])
        return {**ev, **{k: row[k] for k in ("sold", "capacity", "gross", "state", "venue", "city", "checked_in")}, "types": types, "promos": promos, "waitlist": waiting,
                "venue_info": self.db.row("SELECT * FROM venues WHERE id = ?", [ev["venue_id"]]), "checks": self.publish_checks(ev)}

    def publish_checks(self, ev: dict[str, Any]) -> list[dict[str, Any]]:
        types = self.db.rows("SELECT * FROM ticket_types WHERE event_id = ? AND hidden = 0", [ev["id"]])
        return [{"ok": bool(ev["title"].strip()), "text": "Title"}, {"ok": bool(ev["venue_id"]), "text": "Venue"}, {"ok": bool(types), "text": "At least one ticket type"},
                {"ok": all(t["quantity"] > 0 for t in types) and bool(types), "text": "Every ticket type has a quantity"}, {"ok": bool(ev["description"].strip()), "text": "Description"},
                {"ok": ev["starts_at"] > self.now_s(), "text": "Start date in the future"}]

    def _check_venue_free(self, venue_id: int, start: str, end: str, skip: int = 0) -> None:
        """R19: a venue hosts one event at a time."""
        s, e = self.parse(start), self.parse(end)
        for o in self.db.rows("SELECT * FROM events WHERE venue_id = ? AND status != 'cancelled' AND id != ?", [venue_id, skip]):
            os_ = self.parse(o["starts_at"])
            oe = self.parse(o["ends_at"]) if o["ends_at"] else os_ + timedelta(hours=3)
            self.need(not (s < oe and os_ < e), f"The venue is already booked for '{o['title']}' at that time.", "R19")

    def save_event(self, org_id: int, data: dict[str, Any], event_id: int | None = None) -> dict[str, Any]:
        title = str(data.get("title", "")).strip()
        self.need(len(title) >= 3, "Give the event a title of at least 3 characters.")
        cat = str(data.get("category", ""))
        self.need(cat in CATEGORIES, "Pick a category.")
        venue = self.db.row("SELECT * FROM venues WHERE id = ?", [data.get("venue_id")])
        self.need(venue is not None, "Pick a venue.")
        assert venue is not None
        start = str(data.get("starts_at", ""))
        self.parse(start)
        end = str(data.get("ends_at") or "") or (self.parse(start) + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
        self.need(self.parse(end) > self.parse(start), "The event must end after it starts.")
        if event_id is None:
            self.need(start > self.now_s(), "The start must be in the future.")
        self._check_venue_free(venue["id"], start, end, event_id or 0)
        seating = str(data.get("seating", "general"))
        self.need(seating in ("general", "reserved"), "Seating is general or reserved.")
        if seating == "reserved":
            self.need(self.db.value("SELECT COUNT(*) FROM sections WHERE venue_id = ? AND kind = 'seated'", [venue["id"]], 0) > 0, "This venue has no seated sections. Use general admission.")
        vals = {"title": title, "subtitle": str(data.get("subtitle", ""))[:120], "category": cat, "description": str(data.get("description", "")), "venue_id": venue["id"],
                "starts_at": start, "ends_at": end, "doors_at": str(data.get("doors_at", "")), "seating": seating, "age_min": int(data.get("age_min") or 0),
                "presale_code": str(data.get("presale_code", "")).strip().upper(), "refundable": 0 if data.get("refundable") is False else 1,
                "tags": str(data.get("tags", "")), "hue": int(data.get("hue") or (sum(map(ord, title)) % 360)), "sales_start": str(data.get("sales_start", ""))}
        if event_id is None:
            vals.update({"organizer_id": org_id, "status": "draft", "created_at": self.stamp()})
            event_id = self.db.insert("events", vals)
            if seating == "reserved":
                self._make_seats(event_id, venue["id"])
        else:
            cur = self.get_event(event_id)
            self.need(cur["organizer_id"] == org_id, "That event belongs to another organizer.")
            sold = self.db.value("SELECT COUNT(*) FROM tickets WHERE event_id = ? AND status IN ('valid','used')", [event_id], 0)
            if sold:
                self.need(venue["id"] == cur["venue_id"] and seating == cur["seating"], "Venue and seating cannot change after tickets are sold.")
            self.db.update("events", event_id, vals)
        self.log("organizer", "event saved", title)
        return self.manage(event_id)

    def _make_seats(self, event_id: int, venue_id: int) -> None:
        tiers: dict[str, int] = {}
        for sec in self.db.rows("SELECT * FROM sections WHERE venue_id = ? AND kind = 'seated'", [venue_id]):
            tiers.setdefault(sec["tier"], 0)
            tiers[sec["tier"]] += sec["rows_count"] * sec["seats_per_row"]
        for sec in self.db.rows("SELECT * FROM sections WHERE venue_id = ? AND kind = 'standing'", [venue_id]):
            self.db.insert("ticket_types", {"event_id": event_id, "name": sec["name"] + " (standing)", "description": "Standing area, no seat number", "price": TIER_PRICES.get(sec["tier"], 8000),
                                            "quantity": sec["rows_count"] * sec["seats_per_row"], "kind": "paid", "tier": sec["tier"], "sort": 9, "max_per_order": 8})
        ids: dict[str, int] = {}
        for n, (tier, qty) in enumerate(sorted(tiers.items())):
            ids[tier] = self.db.insert("ticket_types", {"event_id": event_id, "name": TIER_NAMES.get(tier, tier), "description": f"Reserved seat, {TIER_NAMES.get(tier, tier)} section",
                                                        "price": TIER_PRICES.get(tier, 8000), "quantity": qty, "kind": "paid", "tier": tier, "sort": n, "max_per_order": 8})
        con = self.db.connect()
        for sec in self.db.rows("SELECT * FROM sections WHERE venue_id = ? AND kind = 'seated'", [venue_id]):
            price = TIER_PRICES.get(sec["tier"], 8000)
            for r in range(sec["rows_count"]):
                label = chr(65 + r)
                con.executemany("INSERT INTO event_seats (event_id, section_id, row_label, seat_no, price, type_id, status) VALUES (?, ?, ?, ?, ?, ?, 'free')",
                                [(event_id, sec["id"], label, n + 1, price, ids[sec["tier"]]) for n in range(sec["seats_per_row"])])
        con.commit()

    def publish(self, event_id: int, publish: bool = True) -> dict[str, Any]:
        ev = self.get_event(event_id)
        if publish:
            bad = [c["text"] for c in self.publish_checks(ev) if not c["ok"]]
            self.need(not bad, "Before publishing, fix: " + ", ".join(bad) + ".", "R14")
            self.db.update("events", event_id, {"status": "on_sale"})
        else:
            self.need(self.db.value("SELECT COUNT(*) FROM tickets WHERE event_id = ? AND status IN ('valid','used')", [event_id], 0) == 0, "An event with sold tickets cannot go back to draft. Cancel it instead.")
            self.db.update("events", event_id, {"status": "draft"})
        self.log("organizer", "publish" if publish else "unpublish", ev["title"])
        return self.manage(event_id)

    def cancel_event(self, event_id: int, reason: str = "") -> dict[str, Any]:
        """R15: cancelling refunds every order in full, buyer fees included."""
        ev = self.get_event(event_id)
        self.need(ev["status"] != "cancelled", "The event is already cancelled.")
        self.need(self.event_state(ev) != "past", "A past event cannot be cancelled.")
        n = 0
        for o in self.db.rows("SELECT code FROM orders WHERE event_id = ? AND status IN ('paid','part_refunded')", [event_id]):
            if self.db.value("SELECT COUNT(*) FROM tickets t JOIN orders o ON o.id = t.order_id WHERE o.code = ? AND t.status = 'valid'", [o["code"]], 0):
                self.refund(o["code"], None, reason or "Event cancelled", "organizer", force=True)
                n += 1
        self.db.run("UPDATE holds SET status = 'released' WHERE event_id = ? AND status = 'active'", [event_id])
        self.db.update("events", event_id, {"status": "cancelled"})
        self.log("organizer", "cancel", f"{ev['title']} {n} orders refunded")
        return {"refunded_orders": n, "event": self.manage(event_id)}

    def duplicate(self, event_id: int) -> dict[str, Any]:
        ev = self.get_event(event_id)
        start = (self.parse(ev["starts_at"]) + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
        for _ in range(60):
            try:
                end = (self.parse(start) + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M")
                self._check_venue_free(ev["venue_id"], start, end)
                break
            except Exception:
                start = (self.parse(start) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        if start <= self.now_s():
            start = (self.now() + timedelta(days=14)).strftime("%Y-%m-%dT10:00")
        data = {k: ev[k] for k in ("title", "subtitle", "category", "description", "venue_id", "seating", "age_min", "tags", "hue", "presale_code")}
        data.update({"title": ev["title"] + " (copy)", "starts_at": start, "ends_at": ""})
        new = self.save_event(ev["organizer_id"], data)
        if ev["seating"] == "general":
            for t in self.db.rows("SELECT * FROM ticket_types WHERE event_id = ?", [event_id]):
                self.db.insert("ticket_types", {k: t[k] for k in ("name", "description", "price", "quantity", "min_per_order", "max_per_order", "kind", "tier", "sort")} | {"event_id": new["id"]})
        return self.manage(new["id"])

    # ------------------------------------------------------------ ticket types and promos
    def save_type(self, event_id: int, data: dict[str, Any], type_id: int | None = None) -> dict[str, Any]:
        ev = self.get_event(event_id)
        name = str(data.get("name", "")).strip()
        self.need(len(name) >= 2, "Give the ticket a name.")
        price = int(data.get("price") or 0)
        qty = int(data.get("quantity") or 0)
        self.need(price >= 0, "The price cannot be negative.")
        self.need(qty >= 1, "Offer at least 1 ticket.")
        kind = str(data.get("kind", "paid"))
        self.need(kind in ("paid", "free", "vip", "presale"), "Pick a ticket kind.")
        if kind == "free":
            price = 0
        mn, mx = int(data.get("min_per_order") or 1), int(data.get("max_per_order") or 8)
        self.need(1 <= mn <= mx <= 8, "Per-order limits must be between 1 and 8, minimum not above maximum.", "R3")
        start, end = str(data.get("sale_start", "")), str(data.get("sale_end", ""))
        if start and end:
            self.need(self.parse(end) > self.parse(start), "Sales must end after they start.")
        if kind == "presale":
            self.need(bool(ev["presale_code"]), "Set a presale code on the event first.", "R17")
        vals = {"name": name, "description": str(data.get("description", "")), "price": price, "quantity": qty, "min_per_order": mn, "max_per_order": mx,
                "sale_start": start, "sale_end": end, "kind": kind, "hidden": 1 if data.get("hidden") else 0}
        if type_id is None:
            self.need(ev["seating"] == "general", "Reserved events price their tiers from the seat map.")
            vals.update({"event_id": event_id, "sort": self.db.value("SELECT COUNT(*) FROM ticket_types WHERE event_id = ?", [event_id], 0)})
            type_id = self.db.insert("ticket_types", vals)
        else:
            cur = self.get_type(type_id)
            self.need(qty >= cur["sold"], f"Capacity cannot go below the {cur['sold']} tickets already sold.", "R16")
            if ev["seating"] == "reserved":
                vals["quantity"] = cur["quantity"]
            self.db.update("ticket_types", type_id, vals)
            if ev["seating"] == "reserved":
                self.db.run("UPDATE event_seats SET price = ? WHERE type_id = ? AND status IN ('free','blocked')", [price, type_id])
        self.notify_waitlist(event_id)
        return self.manage(event_id)

    def delete_type(self, type_id: int) -> dict[str, Any]:
        tt = self.get_type(type_id)
        self.need(tt["sold"] == 0, "Tickets of this type were sold. Hide it instead of deleting.")
        self.need(self.db.value("SELECT COUNT(*) FROM event_seats WHERE type_id = ?", [type_id], 0) == 0, "Seat map prices cannot be deleted.")
        self.db.run("DELETE FROM ticket_types WHERE id = ?", [type_id])
        return self.manage(tt["event_id"])

    def save_promo(self, org_id: int, data: dict[str, Any]) -> dict[str, Any]:
        code = str(data.get("code", "")).strip().upper().replace(" ", "")
        self.need(3 <= len(code) <= 20, "A code needs 3 to 20 letters or digits.")
        kind = str(data.get("kind", "percent"))
        self.need(kind in ("percent", "amount"), "Pick percent or amount.")
        value = int(data.get("value") or 0)
        self.need(value > 0 and (kind == "amount" or value <= 100), "Enter a discount between 1 and 100 percent." if kind == "percent" else "Enter a discount amount.")
        ev_id = int(data["event_id"]) if data.get("event_id") else None
        if ev_id:
            self.need(self.get_event(ev_id)["organizer_id"] == org_id, "That event belongs to another organizer.")
        self.need(not self.db.value("SELECT 1 FROM promos WHERE UPPER(code) = ? AND COALESCE(event_id, 0) = ? AND organizer_id = ?", [code, ev_id or 0, org_id], 0), "That code already exists.")
        pid = self.db.insert("promos", {"event_id": ev_id, "organizer_id": org_id, "code": code, "kind": kind, "value": value, "max_uses": int(data.get("max_uses") or 0),
                                        "starts": str(data.get("starts", "")), "ends": str(data.get("ends", "")), "min_tickets": int(data.get("min_tickets") or 1),
                                        "type_id": int(data["type_id"]) if data.get("type_id") else None, "active": 1})
        return self.db.row("SELECT * FROM promos WHERE id = ?", [pid]) or {}

    def promos(self, org_id: int) -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT p.*, e.title event_title FROM promos p LEFT JOIN events e ON e.id = p.event_id WHERE p.organizer_id = ? ORDER BY p.id DESC", [org_id])
        for p in rows:
            p["revenue"] = self.db.value("SELECT SUM(total) FROM orders WHERE promo_id = ?", [p["id"]], 0)
            p["saved"] = self.db.value("SELECT SUM(discount) FROM orders WHERE promo_id = ?", [p["id"]], 0)
        return rows

    def toggle_promo(self, promo_id: int) -> dict[str, Any]:
        p = self.db.row("SELECT * FROM promos WHERE id = ?", [promo_id])
        self.need(p is not None, "Promo not found.")
        assert p is not None
        self.db.update("promos", promo_id, {"active": 0 if p["active"] else 1})
        return {"active": not p["active"]}

    # ------------------------------------------------------------ attendees and check-in
    def attendees(self, event_id: int, q: str = "", status: str = "") -> list[dict[str, Any]]:
        sql = ("SELECT t.id, t.code, t.holder_name, t.holder_email, t.status, t.price, t.checked_in_at, t.transferred, tt.name type_name, o.code order_code, o.channel, "
               "s.row_label, s.seat_no, sec.name section FROM tickets t JOIN ticket_types tt ON tt.id = t.type_id JOIN orders o ON o.id = t.order_id "
               "LEFT JOIN event_seats s ON s.id = t.seat_id LEFT JOIN sections sec ON sec.id = s.section_id WHERE t.event_id = ?")
        args: list[Any] = [event_id]
        if status:
            sql += " AND t.status = ?"
            args.append(status)
        if q.strip():
            sql += " AND (LOWER(t.holder_name) LIKE ? OR LOWER(t.holder_email) LIKE ? OR t.code LIKE ? OR o.code LIKE ?)"
            like = f"%{q.strip().lower()}%"
            args += [like, like, q.strip().upper() + "%", q.strip().upper() + "%"]
        return self.db.rows(sql + " ORDER BY t.holder_name, t.id LIMIT 500", args)

    def checkin(self, event_id: int, code: str, gate: str = "A", staff: str = "Door team") -> dict[str, Any]:
        """R12: a ticket checks in once. Every scan is written to the log, even the ones that fail."""
        ev = self.get_event(event_id)
        code = (code or "").strip().upper()
        self.need(bool(code), "Scan or type a ticket code.")
        t = self.db.row("SELECT * FROM tickets WHERE code = ?", [code])
        now = self.stamp()
        if t is None:
            self.db.insert("checkins", {"ticket_id": None, "event_id": event_id, "at": now, "gate": gate, "staff": staff, "result": "unknown"})
            self.need(False, "Unknown ticket code.")
        assert t is not None
        if t["event_id"] != event_id:
            self.db.insert("checkins", {"ticket_id": t["id"], "event_id": event_id, "at": now, "gate": gate, "staff": staff, "result": "wrong_event"})
            self.need(False, "This ticket is for a different event.")
        if ev["status"] == "cancelled":
            self.need(False, "This event was cancelled.")
        if t["status"] == "refunded" or t["status"] == "void":
            self.db.insert("checkins", {"ticket_id": t["id"], "event_id": event_id, "at": now, "gate": gate, "staff": staff, "result": "refunded"})
            self.need(False, "This ticket was refunded and is not valid.")
        if t["status"] == "used":
            self.db.insert("checkins", {"ticket_id": t["id"], "event_id": event_id, "at": now, "gate": gate, "staff": staff, "result": "duplicate"})
            self.need(False, f"Already scanned at {t['checked_in_at'][11:16]}.", "R12")
        self.db.run("UPDATE tickets SET status = 'used', checked_in_at = ? WHERE id = ?", [now, t["id"]])
        self.db.insert("checkins", {"ticket_id": t["id"], "event_id": event_id, "at": now, "gate": gate, "staff": staff, "result": "ok"})
        seat = self.db.row("SELECT s.row_label, s.seat_no, sec.name section FROM event_seats s JOIN sections sec ON sec.id = s.section_id WHERE s.id = ?", [t["seat_id"]]) if t["seat_id"] else None
        return {"ok": True, "holder": t["holder_name"], "type": self.get_type(t["type_id"])["name"], "seat": seat, "code": code, "stats": self.checkin_stats(event_id)}

    def checkin_stats(self, event_id: int) -> dict[str, Any]:
        total = self.db.value("SELECT COUNT(*) FROM tickets WHERE event_id = ? AND status IN ('valid','used')", [event_id], 0)
        used = self.db.value("SELECT COUNT(*) FROM tickets WHERE event_id = ? AND status = 'used'", [event_id], 0)
        gates = self.db.rows("SELECT gate, COUNT(*) n FROM checkins WHERE event_id = ? AND result = 'ok' GROUP BY gate ORDER BY gate", [event_id])
        recent = self.db.rows("SELECT c.at, c.gate, c.result, t.holder_name, t.code FROM checkins c LEFT JOIN tickets t ON t.id = c.ticket_id WHERE c.event_id = ? ORDER BY c.id DESC LIMIT 12", [event_id])
        issues = self.db.value("SELECT COUNT(*) FROM checkins WHERE event_id = ? AND result != 'ok'", [event_id], 0)
        return {"total": total, "used": used, "gates": gates, "recent": recent, "issues": issues}

    # ------------------------------------------------------------ orders, comps, door sales
    def org_orders(self, org_id: int, event_id: int = 0, q: str = "", status: str = "", limit: int = 200) -> list[dict[str, Any]]:
        sql = ("SELECT o.code, o.buyer_name, o.buyer_email, o.total, o.fees, o.discount, o.status, o.created_at, o.channel, o.method, e.title, e.id event_id, "
               "(SELECT COUNT(*) FROM tickets t WHERE t.order_id = o.id) tickets FROM orders o JOIN events e ON e.id = o.event_id WHERE e.organizer_id = ?")
        args: list[Any] = [org_id]
        if event_id:
            sql += " AND e.id = ?"
            args.append(event_id)
        if status:
            sql += " AND o.status = ?"
            args.append(status)
        if q.strip():
            sql += " AND (LOWER(o.buyer_name) LIKE ? OR LOWER(o.buyer_email) LIKE ? OR o.code LIKE ?)"
            like = f"%{q.strip().lower()}%"
            args += [like, like, q.strip().upper() + "%"]
        return self.db.rows(sql + " ORDER BY o.created_at DESC LIMIT ?", [*args, limit])

    def issue(self, event_id: int, type_id: int, name: str, email: str, qty: int = 1, channel: str = "comp") -> dict[str, Any]:
        """Complimentary tickets and door sales (cash, no buyer fee)."""
        ev = self.get_event(event_id)
        tt = self.get_type(type_id)
        self.need(tt["event_id"] == event_id, "That ticket type belongs to another event.")
        self.need(channel in ("comp", "door"), "Pick comp or door.")
        self.need(ev["seating"] == "general", "Seated events issue tickets from the seat map.")
        self.need(1 <= qty <= 8, "Issue 1 to 8 tickets.", "R3")
        self.need(len((name or "").strip()) >= 2, "Enter a name.")
        email = self.check_email(email)
        self.need(tt["sold"] + qty <= tt["quantity"], "Not enough tickets left of that type.", "R1")
        price = 0 if channel == "comp" else tt["price"]
        oid = self.db.insert("orders", {"code": self.new_code("GP-", "orders"), "event_id": event_id, "buyer_name": name.strip(), "buyer_email": email, "status": "paid",
                                        "subtotal": price * qty, "fees": 0, "discount": 0, "total": price * qty, "method": "cash" if channel == "door" else "comp",
                                        "created_at": self.stamp(), "channel": channel})
        for _ in range(qty):
            self.db.insert("tickets", {"order_id": oid, "event_id": event_id, "type_id": type_id, "holder_name": name.strip(), "holder_email": email,
                                       "code": self.new_code("T", "tickets"), "status": "valid", "price": price, "fee": 0})
        self.db.run("UPDATE ticket_types SET sold = sold + ? WHERE id = ?", [qty, type_id])
        self.log("organizer", channel, f"{qty} x {tt['name']} for {name}")
        return self.order(str(self.db.value("SELECT code FROM orders WHERE id = ?", [oid], "")))

    def block_seats(self, event_id: int, seat_ids: list[int], block: bool = True) -> dict[str, Any]:
        n = 0
        for sid in seat_ids:
            seat = self.db.row("SELECT * FROM event_seats WHERE id = ? AND event_id = ?", [sid, event_id])
            self.need(seat is not None, "Seat not found.")
            assert seat is not None
            if block:
                self.need(seat["status"] == "free", "Only a free seat can be blocked.", "R1")
                self.db.run("UPDATE event_seats SET status = 'blocked' WHERE id = ?", [sid])
                self.db.run("UPDATE ticket_types SET quantity = MAX(sold, quantity - 1) WHERE id = ?", [seat["type_id"]])
                n += 1
            elif seat["status"] == "blocked":
                self.db.run("UPDATE event_seats SET status = 'free' WHERE id = ?", [sid])
                self.db.run("UPDATE ticket_types SET quantity = quantity + 1 WHERE id = ?", [seat["type_id"]])
                n += 1
        return {"changed": n}

    # ------------------------------------------------------------ reports and payouts
    def reports(self, org_id: int) -> dict[str, Any]:
        events = self.org_events(org_id)
        ids = [e["id"] for e in events] or [0]
        marks = ",".join("?" for _ in ids)
        by_channel = self.db.rows(f"SELECT channel, COUNT(*) orders, SUM(total) amount FROM orders WHERE event_id IN ({marks}) AND status != 'cancelled' GROUP BY channel", ids)
        by_type = self.db.rows(f"SELECT tt.name, COUNT(*) tickets, SUM(t.price) amount FROM tickets t JOIN ticket_types tt ON tt.id = t.type_id WHERE t.event_id IN ({marks}) AND t.status IN ('valid','used') GROUP BY tt.name ORDER BY amount DESC LIMIT 10", ids)
        by_cat = self.db.rows(f"SELECT e.category name, COUNT(*) tickets, SUM(t.price) amount FROM tickets t JOIN events e ON e.id = t.event_id WHERE t.event_id IN ({marks}) AND t.status IN ('valid','used') GROUP BY e.category ORDER BY amount DESC", ids)
        by_city = self.db.rows(f"SELECT COALESCE(c.city, 'Unknown') name, COUNT(*) tickets FROM tickets t JOIN orders o ON o.id = t.order_id LEFT JOIN customers c ON c.id = o.customer_id WHERE t.event_id IN ({marks}) AND t.status IN ('valid','used') GROUP BY name ORDER BY tickets DESC LIMIT 8", ids)
        by_hour = self.db.rows(f"SELECT substr(created_at, 12, 2) h, COUNT(*) n FROM orders WHERE event_id IN ({marks}) GROUP BY h ORDER BY h", ids)
        by_month = self.db.rows(f"SELECT substr(created_at, 1, 7) m, SUM(total) amount, COUNT(*) orders FROM orders WHERE event_id IN ({marks}) AND status != 'cancelled' GROUP BY m ORDER BY m", ids)
        promos = self.promos(org_id)
        gross = sum(e["gross"] for e in events)
        refunds = self.db.value(f"SELECT SUM(amount) FROM refunds WHERE order_id IN (SELECT id FROM orders WHERE event_id IN ({marks}))", ids, 0)
        fees = self.db.value(f"SELECT SUM(fees) FROM orders WHERE event_id IN ({marks}) AND status != 'cancelled'", ids, 0)
        show_rate = []
        for e in events:
            if e["state"] == "past" and e["sold"]:
                show_rate.append({"title": e["title"], "rate": round(e["checked_in"] / e["sold"] * 100)})
        return {"by_channel": by_channel, "by_type": by_type, "by_category": by_cat, "by_city": by_city, "by_hour": by_hour, "by_month": by_month, "promos": promos[:8],
                "totals": {"gross": gross, "refunds": refunds, "buyer_fees": fees, "events": len(events), "tickets": sum(e["sold"] for e in events)}, "show_rate": show_rate[:8],
                "events": sorted(events, key=lambda e: e["gross"], reverse=True)[:10]}

    def payouts(self, org_id: int) -> dict[str, Any]:
        self.build_payouts(org_id)
        rows = self.db.rows("SELECT p.*, e.title FROM payouts p LEFT JOIN events e ON e.id = p.event_id WHERE p.organizer_id = ? ORDER BY p.due DESC", [org_id])
        org = self.db.row("SELECT payout_account FROM organizers WHERE id = ?", [org_id]) or {}
        return {"rows": rows, "paid": sum(r["amount"] for r in rows if r["status"] == "paid"), "scheduled": sum(r["amount"] for r in rows if r["status"] != "paid"),
                "account": org.get("payout_account", "")}

    def build_payouts(self, org_id: int) -> None:
        """Payout = ticket sales (after refunds, without buyer fees) minus the platform fee. Due 3 days after the show."""
        for ev in self.db.rows("SELECT * FROM events WHERE organizer_id = ? AND status IN ('on_sale','cancelled')", [org_id]):
            if self.event_state(ev) != "past":
                continue
            sold = self.db.row("SELECT COUNT(*) n, COALESCE(SUM(price), 0) gross FROM tickets WHERE event_id = ? AND status IN ('valid','used')", [ev["id"]]) or {}
            disc = self.db.value("SELECT SUM(discount) FROM orders WHERE event_id = ? AND status != 'refunded'", [ev["id"]], 0)
            gross = max(0, int(sold.get("gross", 0)) - int(disc))
            fee = self.platform_fee(gross, int(sold.get("n", 0)))
            due = (self.parse(ev["ends_at"] or ev["starts_at"]) + timedelta(days=3)).strftime("%Y-%m-%d")
            status = "paid" if due <= self.now().strftime("%Y-%m-%d") else "scheduled"
            cur = self.db.row("SELECT id FROM payouts WHERE event_id = ?", [ev["id"]])
            vals = {"organizer_id": org_id, "event_id": ev["id"], "gross": gross, "platform_fee": fee, "amount": gross - fee, "status": status, "due": due, "paid_at": due if status == "paid" else ""}
            if cur:
                self.db.update("payouts", cur["id"], vals)
            elif gross:
                self.db.insert("payouts", vals)

    def team(self, org_id: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM team_members WHERE organizer_id = ? ORDER BY id", [org_id])

    def add_member(self, org_id: int, name: str, email: str, role: str) -> list[dict[str, Any]]:
        self.need(len((name or "").strip()) >= 2, "Enter a name.")
        self.check_email(email)
        self.need(role in ("manager", "scanner"), "Pick manager or scanner.")
        self.db.insert("team_members", {"organizer_id": org_id, "name": name.strip(), "email": email.strip().lower(), "role": role})
        return self.team(org_id)

    def activity(self, limit: int = 40) -> list[dict[str, Any]]:
        return self.db.rows("SELECT * FROM activity_log ORDER BY id DESC LIMIT ?", [limit])
