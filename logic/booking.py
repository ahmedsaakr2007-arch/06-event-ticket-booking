"""Fan side, buying: holds, promo codes, checkout, orders, refunds, transfers, waitlist."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import Any

from logic.catalog import Catalog
from logic.core import FMT, HOLD_MINUTES, MAX_PER_BUYER, MAX_PER_ORDER, REFUND_CLOSE_HOURS


class Booking(Catalog):
    # ------------------------------------------------------------ holds
    def hold(self, event_id: int, customer_id: int | None, items: list[dict[str, Any]], seat_ids: list[int] | None = None,
             presale_code: str = "") -> dict[str, Any]:
        self.release_expired()
        ev = self.get_event(event_id)
        state = self.event_state(ev)
        self.need(state in ("on_sale", "live", "sold_out"), "Tickets for this event are not on sale.")
        seat_ids = seat_ids or []
        wanted = [(int(i["type_id"]), int(i.get("qty", 0))) for i in items if int(i.get("qty", 0)) > 0]
        total = sum(q for _, q in wanted) + len(seat_ids)
        self.need(total >= 1, "Choose at least one ticket.")
        self.need(total <= MAX_PER_ORDER, f"You can buy at most {MAX_PER_ORDER} tickets in one order.", "R3")
        if customer_id:
            have = self.db.value("SELECT COUNT(*) FROM tickets t JOIN orders o ON o.id = t.order_id WHERE t.event_id = ? AND o.customer_id = ? AND t.status IN ('valid','used')", [event_id, customer_id], 0)
            self.need(have + total <= MAX_PER_BUYER, f"There is a limit of {MAX_PER_BUYER} tickets per buyer for this event.", "R4")
        lines: list[tuple[int, int | None, int, int]] = []        # type_id, seat_id, qty, price
        for type_id, qty in wanted:
            tt = self.get_type(type_id)
            self.need(tt["event_id"] == event_id, "That ticket does not belong to this event.")
            st = self.type_status(tt, ev)
            if st == "presale":
                self.need(presale_code.strip().upper() == ev["presale_code"].upper(), "This ticket needs a presale code.", "R17")
            else:
                self.need(st == "available", {"sold_out": "That ticket type is sold out. Join the waitlist instead.", "not_yet": "Sales for that ticket have not started.",
                                              "ended": "Sales for that ticket have ended."}.get(st, "That ticket is not available."), "R5")
            self.need(qty >= tt["min_per_order"], f"The minimum for {tt['name']} is {tt['min_per_order']}.")
            self.need(qty <= tt["max_per_order"], f"The maximum for {tt['name']} is {tt['max_per_order']} per order.", "R3")
            free = tt["quantity"] - tt["sold"] - self.held_qty(type_id)
            self.need(qty <= free, f"Only {max(free, 0)} left for {tt['name']}.", "R1")
            lines.append((type_id, None, qty, tt["price"]))
        for sid in seat_ids:
            seat = self.db.row("SELECT * FROM event_seats WHERE id = ?", [sid])
            self.need(seat is not None and seat["event_id"] == event_id, "That seat does not belong to this event.")
            assert seat is not None
            self.need(seat["status"] == "free", "Someone just took that seat. Pick another one.", "R1")
            lines.append((seat["type_id"] or 0, sid, 1, seat["price"]))
        token = secrets.token_urlsafe(12)
        expires = (self.now() + timedelta(minutes=HOLD_MINUTES)).strftime(FMT) + ":00"
        if self.fixed_now is None:
            expires = (datetime.now() + timedelta(minutes=HOLD_MINUTES)).strftime("%Y-%m-%dT%H:%M:%S")
        hid = self.db.insert("holds", {"token": token, "event_id": event_id, "customer_id": customer_id, "expires_at": expires, "status": "active", "created_at": self.stamp()})
        for type_id, seat_id, qty, price in lines:
            self.db.insert("hold_items", {"hold_id": hid, "type_id": type_id, "seat_id": seat_id, "qty": qty, "price": price})
            if seat_id:
                self.db.run("UPDATE event_seats SET status = 'held', hold_id = ? WHERE id = ?", [hid, seat_id])
        return self.hold_info(token)

    def _hold(self, token: str, must_be_active: bool = True) -> dict[str, Any]:
        self.release_expired()
        h = self.db.row("SELECT * FROM holds WHERE token = ?", [token])
        self.need(h is not None, "This cart does not exist any more.")
        assert h is not None
        if must_be_active:
            self.need(h["status"] == "active", "Your hold expired after 8 minutes. Please choose your tickets again.", "R2")
        return h

    def hold_info(self, token: str, promo_code: str = "") -> dict[str, Any]:
        h = self._hold(token, False)
        ev = self.get_event(h["event_id"])
        items = self.db.rows(
            "SELECT i.*, t.name type_name, s.row_label, s.seat_no, sec.name section FROM hold_items i JOIN ticket_types t ON t.id = i.type_id "
            "LEFT JOIN event_seats s ON s.id = i.seat_id LEFT JOIN sections sec ON sec.id = s.section_id WHERE i.hold_id = ?", [h["id"]])
        left = 0
        if h["status"] == "active":
            exp = datetime.strptime(h["expires_at"][:19], "%Y-%m-%dT%H:%M:%S")
            ref = self.fixed_now or datetime.now()
            left = max(0, int((exp - ref).total_seconds()))
        return {"token": token, "status": h["status"], "seconds_left": left, "event": self.card(ev, h["customer_id"]), "items": items,
                "age_min": ev["age_min"], "quote": self.quote(token, promo_code) if h["status"] == "active" else None}

    def release(self, token: str) -> dict[str, Any]:
        h = self._hold(token, False)
        if h["status"] == "active":
            self.db.run("UPDATE event_seats SET status = 'free', hold_id = NULL WHERE hold_id = ? AND status = 'held'", [h["id"]])
            self.db.run("UPDATE holds SET status = 'released' WHERE id = ?", [h["id"]])
        return {"released": True}

    # ------------------------------------------------------------ promo and quote
    def check_promo(self, event_id: int, code: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        """R7: validate a promo code. Returns the promo and the discount in cents."""
        code = (code or "").strip().upper()
        if not code:
            return {"promo": None, "discount": 0}
        ev = self.get_event(event_id)
        promo = self.db.row("SELECT * FROM promos WHERE UPPER(code) = ? AND (event_id = ? OR (event_id IS NULL AND organizer_id = ?))", [code, event_id, ev["organizer_id"]])
        self.need(promo is not None, "That promo code is not valid for this event.", "R7")
        assert promo is not None
        self.need(bool(promo["active"]), "That promo code is switched off.", "R7")
        now = self.now_s()
        self.need(not promo["starts"] or now >= promo["starts"], "That promo code has not started yet.", "R7")
        self.need(not promo["ends"] or now <= promo["ends"], "That promo code has expired.", "R7")
        self.need(not promo["max_uses"] or promo["used"] < promo["max_uses"], "That promo code has been used up.", "R7")
        eligible = [i for i in items if not promo["type_id"] or i["type_id"] == promo["type_id"]]
        qty = sum(i["qty"] for i in eligible)
        self.need(qty >= max(1, promo["min_tickets"]), f"This code needs at least {promo['min_tickets']} eligible tickets.", "R7")
        base = sum(i["price"] * i["qty"] for i in eligible)
        disc = round(base * promo["value"] / 100) if promo["kind"] == "percent" else min(promo["value"], base)
        return {"promo": promo, "discount": min(disc, base)}

    def quote(self, token: str, promo_code: str = "") -> dict[str, Any]:
        h = self._hold(token, False)
        items = self.db.rows("SELECT * FROM hold_items WHERE hold_id = ?", [h["id"]])
        subtotal = sum(i["price"] * i["qty"] for i in items)
        fees = sum(self.fee_for(i["price"]) * i["qty"] for i in items)
        promo_name, discount, promo_error = "", 0, ""
        if promo_code.strip():
            try:
                res = self.check_promo(h["event_id"], promo_code, items)
                discount = res["discount"]
                promo_name = res["promo"]["code"] if res["promo"] else ""
            except Exception as exc:                     # a bad code never blocks the cart, it is shown inline
                promo_error = str(exc)
        return {"subtotal": subtotal, "fees": fees, "discount": discount, "total": subtotal + fees - discount, "tickets": sum(i["qty"] for i in items),
                "promo": promo_name, "promo_error": promo_error}

    # ------------------------------------------------------------ checkout
    def checkout(self, token: str, name: str, email: str, method: str = "card", promo_code: str = "", age_ok: bool = False,
                 customer_id: int | None = None, presale_code: str = "") -> dict[str, Any]:
        h = self._hold(token)
        ev = self.get_event(h["event_id"])
        name = (name or "").strip()
        self.need(len(name) >= 2, "Enter the name for the tickets.")
        email = self.check_email(email)
        self.need(method in ("card", "wallet", "bank"), "Choose a payment method.")
        self.need(ev["age_min"] == 0 or age_ok, f"This event is {ev['age_min']}+. Confirm that everyone in your group is old enough.", "R18")
        items = self.db.rows("SELECT * FROM hold_items WHERE hold_id = ?", [h["id"]])
        cust = customer_id or h["customer_id"]
        if not cust:
            existing = self.db.row("SELECT id FROM customers WHERE email = ?", [email])
            cust = existing["id"] if existing else self.db.insert("customers", {"name": name, "email": email, "created_at": self.stamp()})
        qty = sum(i["qty"] for i in items)
        have = self.db.value("SELECT COUNT(*) FROM tickets t JOIN orders o ON o.id = t.order_id WHERE t.event_id = ? AND o.customer_id = ? AND t.status IN ('valid','used')", [ev["id"], cust], 0)
        self.need(have + qty <= MAX_PER_BUYER, f"There is a limit of {MAX_PER_BUYER} tickets per buyer for this event.", "R4")
        for i in items:                                  # R1: the numbers may have moved while the buyer typed
            if i["seat_id"]:
                seat = self.db.row("SELECT status, hold_id FROM event_seats WHERE id = ?", [i["seat_id"]])
                self.need(seat is not None and seat["status"] == "held" and seat["hold_id"] == h["id"], "A seat in your cart was released. Please pick again.", "R1")
        for t_id in {i["type_id"] for i in items if not i["seat_id"]}:
            tt = self.get_type(t_id)
            self.need(tt["sold"] + sum(i["qty"] for i in items if i["type_id"] == t_id) <= tt["quantity"], f"{tt['name']} just sold out.", "R1")
        q = self.quote(token, promo_code)
        self.need(not q["promo_error"], q["promo_error"] or "Promo code problem.", "R7")
        promo_id = None
        if promo_code.strip():
            promo_id = self.check_promo(ev["id"], promo_code, items)["promo"]["id"]
            self.db.run("UPDATE promos SET used = used + 1 WHERE id = ?", [promo_id])
        code = self.new_code("GP-", "orders")
        oid = self.db.insert("orders", {"code": code, "event_id": ev["id"], "customer_id": cust, "buyer_name": name, "buyer_email": email, "status": "paid",
                                        "subtotal": q["subtotal"], "fees": q["fees"], "discount": q["discount"], "total": q["total"], "promo_id": promo_id,
                                        "method": method, "created_at": self.stamp(), "channel": "web"})
        for i in items:
            for _ in range(i["qty"]):
                tid = self.db.insert("tickets", {"order_id": oid, "event_id": ev["id"], "type_id": i["type_id"], "seat_id": i["seat_id"], "holder_name": name, "holder_email": email,
                                                 "code": self.new_code("T", "tickets"), "status": "valid", "price": i["price"], "fee": self.fee_for(i["price"])})
                if i["seat_id"]:
                    self.db.run("UPDATE event_seats SET status = 'sold', hold_id = NULL, ticket_id = ? WHERE id = ?", [tid, i["seat_id"]])
            self.db.run("UPDATE ticket_types SET sold = sold + ? WHERE id = ?", [i["qty"], i["type_id"]])
        self.db.run("UPDATE holds SET status = 'converted' WHERE id = ?", [h["id"]])
        self.db.run("UPDATE customers SET points = points + ? WHERE id = ?", [q["total"] // 100, cust])
        self.db.run("UPDATE waitlist SET status = 'converted' WHERE event_id = ? AND email = ? AND status != 'converted'", [ev["id"], email])
        self.log(name, "order", f"{code} {qty} tickets for event {ev['id']}")
        return self.order(code)

    # ------------------------------------------------------------ orders and tickets
    def order(self, code: str) -> dict[str, Any]:
        o = self.get_order(code)
        ev = self.get_event(o["event_id"])
        tickets = self.db.rows(
            "SELECT t.*, tt.name type_name, s.row_label, s.seat_no, sec.name section FROM tickets t JOIN ticket_types tt ON tt.id = t.type_id "
            "LEFT JOIN event_seats s ON s.id = t.seat_id LEFT JOIN sections sec ON sec.id = s.section_id WHERE t.order_id = ? ORDER BY t.id", [o["id"]])
        refunds = self.db.rows("SELECT * FROM refunds WHERE order_id = ? ORDER BY at", [o["id"]])
        promo = self.db.row("SELECT code FROM promos WHERE id = ?", [o["promo_id"]]) if o["promo_id"] else None
        return {**o, "event": self.card(ev, o["customer_id"]), "tickets": tickets, "refunds": refunds, "promo_code": promo["code"] if promo else "",
                "refund_open": self.refund_open(ev)}

    def refund_open(self, ev: dict[str, Any]) -> bool:
        """R10: refunds close 48 hours before the show."""
        return bool(ev["refundable"]) and ev["status"] != "cancelled" and self.now() <= self.parse(ev["starts_at"]) - timedelta(hours=REFUND_CLOSE_HOURS)

    def my_orders(self, customer_id: int) -> dict[str, Any]:
        rows = self.db.rows("SELECT code FROM orders WHERE customer_id = ? ORDER BY created_at DESC", [customer_id])
        orders = [self.order(r["code"]) for r in rows]
        upcoming = [o for o in orders if o["event"]["state"] in ("on_sale", "live", "sold_out", "upcoming", "cancelled") and o["status"] != "refunded"]
        past = [o for o in orders if o not in upcoming]
        cust = self.db.row("SELECT * FROM customers WHERE id = ?", [customer_id])
        # tickets transferred to this person also show up
        got = self.db.rows("SELECT DISTINCT o.code FROM tickets t JOIN orders o ON o.id = t.order_id WHERE t.holder_email = ? AND o.customer_id != ? AND t.transferred = 1", [cust["email"] if cust else "", customer_id])
        return {"customer": cust, "upcoming": upcoming, "past": past, "received": [self.order(r["code"]) for r in got],
                "tickets": sum(1 for o in upcoming for t in o["tickets"] if t["status"] == "valid")}

    def ticket(self, code: str) -> dict[str, Any]:
        t = self.db.row("SELECT * FROM tickets WHERE code = ?", [code.upper()])
        self.need(t is not None, "Ticket not found.")
        assert t is not None
        return {**t, "order": self.order_code(t["order_id"])}

    def order_code(self, order_id: int) -> str:
        return str(self.db.value("SELECT code FROM orders WHERE id = ?", [order_id], ""))

    # ------------------------------------------------------------ refunds and transfers
    def refund(self, code: str, ticket_codes: list[str] | None = None, reason: str = "", by: str = "buyer", force: bool = False) -> dict[str, Any]:
        o = self.get_order(code)
        ev = self.get_event(o["event_id"])
        if not force:
            self.need(self.refund_open(ev), "Refunds closed 48 hours before the event.", "R10")
        tickets = self.db.rows("SELECT * FROM tickets WHERE order_id = ?", [o["id"]])
        pick = [t for t in tickets if not ticket_codes or t["code"] in ticket_codes]
        self.need(bool(pick), "Choose a ticket to refund.")
        for t in pick:
            self.need(t["status"] != "used", "A ticket that was scanned at the door cannot be refunded.", "R11")
            self.need(t["status"] == "valid", "That ticket was already refunded.")
        amount = 0
        for t in pick:
            share = round(o["discount"] * t["price"] / o["subtotal"]) if o["subtotal"] else 0
            amount += t["price"] - share + (t["fee"] if force else 0)
            self.db.run("UPDATE tickets SET status = 'refunded' WHERE id = ?", [t["id"]])
            self.db.run("UPDATE ticket_types SET sold = MAX(0, sold - 1) WHERE id = ?", [t["type_id"]])
            if t["seat_id"]:
                self.db.run("UPDATE event_seats SET status = 'free', ticket_id = NULL WHERE id = ?", [t["seat_id"]])
        left = self.db.value("SELECT COUNT(*) FROM tickets WHERE order_id = ? AND status IN ('valid','used')", [o["id"]], 0)
        self.db.run("UPDATE orders SET status = ? WHERE id = ?", ["refunded" if left == 0 else "part_refunded", o["id"]])
        fee_back = sum(t["fee"] for t in pick) if force else 0
        self.db.insert("refunds", {"order_id": o["id"], "amount": amount, "fee_refunded": fee_back, "reason": reason, "at": self.stamp(), "by": by})
        self.log(by, "refund", f"{o['code']} {amount}")
        self.notify_waitlist(ev["id"])
        return self.order(o["code"])

    def transfer(self, ticket_code: str, to_name: str, to_email: str) -> dict[str, Any]:
        t = self.db.row("SELECT * FROM tickets WHERE code = ?", [ticket_code.upper()])
        self.need(t is not None, "Ticket not found.")
        assert t is not None
        ev = self.get_event(t["event_id"])
        self.need(t["status"] == "valid", "Only a valid ticket can be transferred.")
        self.need(not t["transferred"], "A ticket can be transferred only once.", "R13")
        self.need(self.event_state(ev) not in ("past", "cancelled"), "This event is over.")
        to_email = self.check_email(to_email)
        self.need(len((to_name or "").strip()) >= 2, "Enter the new holder's name.")
        self.need(to_email != t["holder_email"], "Pick a different person.")
        self.db.run("UPDATE tickets SET holder_name = ?, holder_email = ?, transferred = 1 WHERE id = ?", [to_name.strip(), to_email, t["id"]])
        self.db.insert("transfers", {"ticket_id": t["id"], "from_email": t["holder_email"], "to_email": to_email, "to_name": to_name.strip(), "at": self.stamp()})
        self.log(t["holder_name"], "transfer", f"{t['code']} to {to_email}")
        return self.order(self.order_code(t["order_id"]))

    # ------------------------------------------------------------ waitlist
    def join_waitlist(self, event_id: int, type_id: int | None, email: str, qty: int = 1, customer_id: int | None = None) -> dict[str, Any]:
        ev = self.get_event(event_id)
        email = self.check_email(email)
        self.need(1 <= qty <= MAX_PER_ORDER, f"Ask for 1 to {MAX_PER_ORDER} tickets.", "R3")
        types = self.db.rows("SELECT * FROM ticket_types WHERE event_id = ? AND hidden = 0", [event_id])
        if type_id:
            types = [t for t in types if t["id"] == type_id]
        self.need(bool(types) and all(t["sold"] >= t["quantity"] for t in types), "Tickets are still available. You do not need the waitlist.", "R6")
        dup = self.db.value("SELECT 1 FROM waitlist WHERE event_id = ? AND email = ? AND status = 'waiting' AND COALESCE(type_id, 0) = ?", [event_id, email, type_id or 0], 0)
        self.need(not dup, "You are already on the waitlist.")
        self.db.insert("waitlist", {"event_id": event_id, "type_id": type_id, "customer_id": customer_id, "email": email, "qty": qty, "status": "waiting", "created_at": self.stamp()})
        pos = self.db.value("SELECT COUNT(*) FROM waitlist WHERE event_id = ? AND status = 'waiting'", [event_id], 0)
        self.log(email, "waitlist", f"event {ev['id']}")
        return {"position": pos}

    def notify_waitlist(self, event_id: int) -> int:
        """When tickets come back, the first people in line are marked as notified."""
        n = 0
        for w in self.db.rows("SELECT * FROM waitlist WHERE event_id = ? AND status = 'waiting' ORDER BY id", [event_id]):
            free = self.db.value("SELECT SUM(quantity - sold) FROM ticket_types WHERE event_id = ? AND hidden = 0 AND (? IS NULL OR id = ?)", [event_id, w["type_id"], w["type_id"]], 0)
            if free >= w["qty"]:
                self.db.run("UPDATE waitlist SET status = 'notified' WHERE id = ?", [w["id"]])
                n += 1
        return n

    def my_waitlist(self, customer_id: int) -> list[dict[str, Any]]:
        return self.db.rows("SELECT w.*, e.title FROM waitlist w JOIN events e ON e.id = w.event_id WHERE w.customer_id = ? ORDER BY w.created_at DESC", [customer_id])

    def add_review(self, event_id: int, customer_id: int, rating: int, text: str) -> dict[str, Any]:
        ev = self.get_event(event_id)
        self.need(self.event_state(ev) == "past", "You can review an event after it has happened.")
        self.need(bool(self.db.value("SELECT 1 FROM tickets t JOIN orders o ON o.id = t.order_id WHERE t.event_id = ? AND o.customer_id = ? AND t.status = 'used'", [event_id, customer_id], 0)),
                  "Only people who attended can review.")
        self.need(1 <= rating <= 5, "Pick 1 to 5 stars.")
        self.need(not self.db.value("SELECT 1 FROM reviews WHERE event_id = ? AND customer_id = ?", [event_id, customer_id], 0), "You already reviewed this event.")
        self.db.insert("reviews", {"event_id": event_id, "customer_id": customer_id, "rating": rating, "text": (text or "").strip()[:400], "at": self.stamp()})
        return self.event(event_id, customer_id)

    def customers(self) -> list[dict[str, Any]]:
        return self.db.rows("SELECT id, name, email, city, points FROM customers ORDER BY id LIMIT 12")

    def customer(self, customer_id: int) -> dict[str, Any]:
        c = self.db.row("SELECT * FROM customers WHERE id = ?", [customer_id])
        self.need(c is not None, "Customer not found.")
        assert c is not None
        tier = "Platinum" if c["points"] >= 600 else "Gold" if c["points"] >= 300 else "Silver" if c["points"] >= 100 else "Member"
        return {**c, "tier": tier}
