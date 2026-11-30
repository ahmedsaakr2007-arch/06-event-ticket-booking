"""Fan side, browsing: home page rails, search, event page, seat map."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from logic.core import CATEGORIES, Base


class Catalog(Base):
    # ------------------------------------------------------------ cards
    def type_status(self, tt: dict[str, Any], ev: dict[str, Any]) -> str:
        """R5, R6, R17: why a ticket type can or cannot be bought right now."""
        now = self.now()
        if tt["hidden"]:
            return "hidden"
        if tt["sold"] >= tt["quantity"]:
            return "sold_out"
        if tt["sale_start"] and now < self.parse(tt["sale_start"]):
            return "not_yet"
        if tt["sale_end"] and now > self.parse(tt["sale_end"]):
            return "ended"
        if ev["sales_start"] and now < self.parse(ev["sales_start"]) and tt["kind"] != "presale":
            return "not_yet"
        if tt["kind"] == "presale" and ev["presale_code"]:
            return "presale"
        return "available"

    def card(self, ev: dict[str, Any], customer_id: int | None = None) -> dict[str, Any]:
        ven = self.db.row("SELECT name, city, country FROM venues WHERE id = ?", [ev["venue_id"]]) or {}
        org = self.db.row("SELECT name, color FROM organizers WHERE id = ?", [ev["organizer_id"]]) or {}
        types = self.db.rows("SELECT * FROM ticket_types WHERE event_id = ? AND hidden = 0", [ev["id"]])
        open_types = [t for t in types if t["sold"] < t["quantity"]]
        prices = [t["price"] for t in (open_types or types)]
        rating = self.db.row("SELECT AVG(rating) a, COUNT(*) n FROM reviews WHERE event_id = ?", [ev["id"]]) or {}
        left = sum(t["quantity"] - t["sold"] for t in types)
        total = sum(t["quantity"] for t in types)
        fav = bool(customer_id and self.db.value("SELECT 1 FROM favorites WHERE customer_id = ? AND event_id = ?", [customer_id, ev["id"]], 0))
        return {"id": ev["id"], "title": ev["title"], "subtitle": ev["subtitle"], "category": ev["category"], "starts_at": ev["starts_at"],
                "doors_at": ev["doors_at"], "venue": ven.get("name", ""), "city": ven.get("city", ""), "country": ven.get("country", ""), "hue": ev["hue"],
                "organizer": org.get("name", ""), "organizer_color": org.get("color", ""), "from_price": min(prices) if prices else 0,
                "state": self.event_state(ev), "featured": bool(ev["featured"]), "seating": ev["seating"], "age_min": ev["age_min"],
                "left": left, "total": total, "rating": round(rating["a"], 1) if rating.get("a") else 0, "reviews": rating.get("n", 0),
                "fav": fav, "free": bool(prices) and max(prices) == 0, "tags": ev["tags"]}

    def _live_events(self) -> list[dict[str, Any]]:
        rows = self.db.rows("SELECT * FROM events WHERE status = 'on_sale' ORDER BY starts_at")
        cutoff = (self.now() - timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        return [r for r in rows if r["starts_at"] >= cutoff]

    # ------------------------------------------------------------ home
    def home(self, customer_id: int | None = None) -> dict[str, Any]:
        events = self._live_events()
        cards = [self.card(e, customer_id) for e in events]
        today = self.now().date()
        weekend_start = today + timedelta(days=(5 - today.weekday()) % 7)
        weekend_end = weekend_start + timedelta(days=2)
        trending = self.db.rows(
            "SELECT t.event_id id, COUNT(*) n FROM tickets t JOIN events e ON e.id = t.event_id WHERE t.status IN ('valid','used') AND e.status = 'on_sale' "
            "AND e.starts_at >= ? GROUP BY t.event_id ORDER BY n DESC LIMIT 12", [self.now_s()])
        by_id = {c["id"]: c for c in cards}
        cust = self.db.row("SELECT * FROM customers WHERE id = ?", [customer_id]) if customer_id else None
        liked = {r["category"] for r in self.db.rows(
            "SELECT DISTINCT e.category FROM tickets t JOIN events e ON e.id = t.event_id JOIN orders o ON o.id = t.order_id WHERE o.customer_id = ?", [customer_id])} if customer_id else set()
        counts = {c: sum(1 for x in cards if x["category"] == c) for c in CATEGORIES}
        return {
            "hero": [c for c in cards if c["featured"]][:5] or cards[:5],
            "weekend": [c for c in cards if weekend_start.isoformat() <= c["starts_at"][:10] <= weekend_end.isoformat()][:8],
            "trending": [dict(by_id[t["id"]], sold_recent=t["n"]) for t in trending if t["id"] in by_id][:8],
            "near": [c for c in cards if cust and c["city"] == cust["city"]][:8],
            "for_you": [c for c in cards if c["category"] in liked][:8],
            "new": sorted(cards, key=lambda c: c["id"], reverse=True)[:8],
            "free": [c for c in cards if c["free"]][:6],
            "categories": [{"name": k, "count": v} for k, v in counts.items()],
            "cities": sorted({c["city"] for c in cards}),
            "total": len(cards), "city": cust["city"] if cust else "",
        }

    def search(self, q: str = "", category: str = "", city: str = "", start: str = "", end: str = "", max_price: int = 0, sort: str = "date",
               free: bool = False, customer_id: int | None = None, include_past: bool = False) -> dict[str, Any]:
        events = self._live_events() if not include_past else self.db.rows("SELECT * FROM events WHERE status = 'on_sale' ORDER BY starts_at DESC")
        out = []
        needle = (q or "").strip().lower()
        for e in events:
            c = self.card(e, customer_id)
            hay = " ".join([c["title"], c["subtitle"], c["venue"], c["city"], c["organizer"], c["category"], c["tags"]]).lower()
            if needle and needle not in hay:
                continue
            if category and c["category"] != category:
                continue
            if city and c["city"] != city:
                continue
            if start and c["starts_at"][:10] < start:
                continue
            if end and c["starts_at"][:10] > end:
                continue
            if max_price and c["from_price"] > max_price:
                continue
            if free and not c["free"]:
                continue
            out.append(c)
        if sort == "price":
            out.sort(key=lambda c: c["from_price"])
        elif sort == "popular":
            out.sort(key=lambda c: c["total"] - c["left"], reverse=True)
        elif sort == "rating":
            out.sort(key=lambda c: c["rating"], reverse=True)
        return {"count": len(out), "events": out}

    # ------------------------------------------------------------ event page
    def event(self, event_id: int, customer_id: int | None = None) -> dict[str, Any]:
        ev = self.get_event(event_id)
        card = self.card(ev, customer_id)
        types = []
        for tt in self.db.rows("SELECT * FROM ticket_types WHERE event_id = ? AND hidden = 0 ORDER BY sort, price", [event_id]):
            st = self.type_status(tt, ev)
            types.append({**tt, "status": st, "left": tt["quantity"] - tt["sold"], "fee": self.fee_for(tt["price"]),
                          "max": min(tt["max_per_order"], tt["quantity"] - tt["sold"])})
        venue = self.db.row("SELECT * FROM venues WHERE id = ?", [ev["venue_id"]])
        org = self.db.row("SELECT id, name, color, about, verified FROM organizers WHERE id = ?", [ev["organizer_id"]])
        reviews = self.db.rows("SELECT r.rating, r.text, r.at, c.name FROM reviews r LEFT JOIN customers c ON c.id = r.customer_id WHERE r.event_id = ? ORDER BY r.at DESC LIMIT 8", [event_id])
        similar = [self.card(e, customer_id) for e in self._live_events() if e["id"] != event_id and (e["category"] == ev["category"] or e["venue_id"] == ev["venue_id"])][:4]
        waiting = self.db.value("SELECT COUNT(*) FROM waitlist WHERE event_id = ? AND status = 'waiting'", [event_id], 0)
        mine = self.db.value("SELECT COUNT(*) FROM tickets t JOIN orders o ON o.id = t.order_id WHERE t.event_id = ? AND o.customer_id = ? AND t.status IN ('valid','used')", [event_id, customer_id or -1], 0)
        return {**card, "description": ev["description"], "ends_at": ev["ends_at"], "sales_start": ev["sales_start"], "refundable": bool(ev["refundable"]),
                "presale": bool(ev["presale_code"]), "types": types, "venue_info": venue, "organizer_info": org, "reviews": reviews, "similar": similar,
                "waiting": waiting, "my_tickets": mine, "can_review": mine > 0 and card["state"] == "past",
                "refund_until": (self.parse(ev["starts_at"]) - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M")}

    def seatmap(self, event_id: int) -> dict[str, Any]:
        ev = self.get_event(event_id)
        self.release_expired()
        secs = self.db.rows("SELECT * FROM sections WHERE venue_id = ? ORDER BY id", [ev["venue_id"]])
        out = []
        for s in secs:
            stats = self.db.row("SELECT COUNT(*) n, SUM(status = 'free') free, MIN(CASE WHEN status = 'free' THEN price END) low FROM event_seats WHERE event_id = ? AND section_id = ?",
                                [event_id, s["id"]]) or {}
            out.append({**s, "total": stats.get("n") or 0, "free": stats.get("free") or 0, "low": stats.get("low") or 0})
        return {"event_id": event_id, "seating": ev["seating"], "sections": out, "venue": self.db.row("SELECT name, layout FROM venues WHERE id = ?", [ev["venue_id"]])}

    def seats(self, event_id: int, section_id: int) -> dict[str, Any]:
        self.release_expired()
        rows = self.db.rows("SELECT id, row_label, seat_no, price, status, type_id FROM event_seats WHERE event_id = ? AND section_id = ? ORDER BY row_label, seat_no", [event_id, section_id])
        sec = self.db.row("SELECT * FROM sections WHERE id = ?", [section_id])
        return {"section": sec, "seats": rows}

    def categories(self) -> list[dict[str, Any]]:
        return [{"name": c, "count": self.db.value("SELECT COUNT(*) FROM events WHERE category = ? AND status = 'on_sale'", [c], 0)} for c in CATEGORIES]

    def toggle_favorite(self, customer_id: int, event_id: int) -> dict[str, Any]:
        had = self.db.value("SELECT 1 FROM favorites WHERE customer_id = ? AND event_id = ?", [customer_id, event_id], 0)
        if had:
            self.db.run("DELETE FROM favorites WHERE customer_id = ? AND event_id = ?", [customer_id, event_id])
        else:
            self.get_event(event_id)
            self.db.run("INSERT INTO favorites (customer_id, event_id) VALUES (?, ?)", [customer_id, event_id])
        return {"fav": not had}

    def favorites(self, customer_id: int) -> list[dict[str, Any]]:
        return [self.card(self.get_event(r["event_id"]), customer_id) for r in self.db.rows("SELECT event_id FROM favorites WHERE customer_id = ?", [customer_id])]
