"""Business rule tests for Gatepass (R1-R20). Each test seeds nothing: it builds a tiny database of its own."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database  # noqa: E402
from data.seed import seed  # noqa: E402
from logic.exceptions import ValidationError  # noqa: E402
from logic.hub import GatepassHub  # noqa: E402

_DB = os.path.join(tempfile.mkdtemp(), "t.db")
seed(_DB)


class HubTest(unittest.TestCase):
    hub: GatepassHub

    @classmethod
    def setUpClass(cls):
        cls.db = Database(_DB)
        cls.db.connect()
        cls.hub = GatepassHub(cls.db)

    def general_event(self) -> dict:
        return next(e for e in self.hub.search(include_past=False)["events"] if e["seating"] == "general" and e["left"] > 30 and e["from_price"] > 0 and not e["age_min"])

    def reserved_event(self) -> dict:
        return next(e for e in self.hub.search()["events"] if e["seating"] == "reserved" and e["left"] > 50 and e["title"].startswith("Nights"))

    def buy(self, ev: dict, qty: int = 1, **kw):
        tt = next(t for t in self.hub.event(ev["id"])["types"] if t["status"] == "available" and t["price"] > 0 and t["left"] > qty)
        info = self.hub.hold(ev["id"], None, [{"type_id": tt["id"], "qty": qty}])
        return self.hub.checkout(info["token"], kw.get("name", "Test Buyer"), kw.get("email", "buyer@test.example"), "card", kw.get("promo", ""), True)

    def test_seeded(self):
        self.assertGreaterEqual(len(self.hub.search()["events"]), 25)
        self.assertGreater(self.db.value("SELECT COUNT(*) FROM tickets"), 3000)

    def test_fee_rules_r8_r9(self):
        self.assertEqual(self.hub.fee_for(0), 0)
        self.assertEqual(self.hub.fee_for(5000), 650)
        self.assertEqual(self.hub.fee_for(400), 100)           # capped at 25% of the price

    def test_buy_general_and_counts(self):
        ev = self.general_event()
        before = self.hub.event(ev["id"])["left"]
        order = self.buy(ev, 2)
        self.assertEqual(len(order["tickets"]), 2)
        self.assertEqual(self.hub.event(ev["id"])["left"], before - 2)
        self.assertEqual(order["total"], order["subtotal"] + order["fees"] - order["discount"])

    def test_max_per_order_r3(self):
        ev = self.general_event()
        tt = next(t for t in self.hub.event(ev["id"])["types"] if t["left"] > 10)
        with self.assertRaises(ValidationError) as ctx:
            self.hub.hold(ev["id"], None, [{"type_id": tt["id"], "qty": 9}])
        self.assertEqual(ctx.exception.rule, "R3")

    def test_seat_sold_once_r1(self):
        ev = self.reserved_event()
        sec = self.hub.seatmap(ev["id"])["sections"][1]
        seat = next(s for s in self.hub.seats(ev["id"], sec["id"])["seats"] if s["status"] == "free")
        self.hub.hold(ev["id"], None, [], [seat["id"]])
        with self.assertRaises(ValidationError) as ctx:
            self.hub.hold(ev["id"], None, [], [seat["id"]])
        self.assertEqual(ctx.exception.rule, "R1")

    def test_hold_expires_r2(self):
        ev = self.reserved_event()
        sec = max((x for x in self.hub.seatmap(ev["id"])["sections"] if x["kind"] == "seated"), key=lambda x: x["free"])
        seat = [s for s in self.hub.seats(ev["id"], sec["id"])["seats"] if s["status"] == "free"][5]
        info = self.hub.hold(ev["id"], None, [], [seat["id"]])
        self.hub.fixed_now = datetime.now() + timedelta(minutes=9)
        try:
            self.hub.release_expired()
            self.assertEqual(self.db.value("SELECT status FROM event_seats WHERE id = ?", [seat["id"]], ""), "free")
            with self.assertRaises(ValidationError) as ctx:
                self.hub.checkout(info["token"], "Late Buyer", "late@test.example", "card", "", True)
            self.assertEqual(ctx.exception.rule, "R2")
        finally:
            self.hub.fixed_now = None

    def test_promo_r7(self):
        ev = self.general_event()
        org = self.db.value("SELECT organizer_id FROM events WHERE id = ?", [ev["id"]])
        code = self.hub.save_promo(org, {"code": "TESTPROMO", "kind": "percent", "value": 50, "event_id": ev["id"]})["code"]
        order = self.buy(ev, 2, promo=code)
        self.assertEqual(order["discount"], round(order["subtotal"] * 0.5))
        with self.assertRaises(ValidationError):
            self.buy(ev, 1, promo="NOPE123")
        with self.assertRaises(ValidationError) as ctx:
            self.hub.save_promo(org, {"code": "TESTPROMO", "kind": "percent", "value": 10, "event_id": ev["id"]})
        self.assertIn("already", str(ctx.exception))

    def test_email_r20(self):
        ev = self.general_event()
        tt = next(t for t in self.hub.event(ev["id"])["types"] if t["left"] > 3)
        info = self.hub.hold(ev["id"], None, [{"type_id": tt["id"], "qty": 1}])
        with self.assertRaises(ValidationError) as ctx:
            self.hub.checkout(info["token"], "Bad Mail", "not-an-email", "card", "", True)
        self.assertEqual(ctx.exception.rule, "R20")

    def test_age_limit_r18(self):
        ev = next(e for e in self.hub.search()["events"] if e["age_min"] and e["left"] > 20 and e["seating"] == "general")
        tt = next(t for t in self.hub.event(ev["id"])["types"] if t["left"] > 3 and t["status"] == "available")
        info = self.hub.hold(ev["id"], None, [{"type_id": tt["id"], "qty": 1}])
        with self.assertRaises(ValidationError) as ctx:
            self.hub.checkout(info["token"], "Young Fan", "young@test.example", "card", "", False)
        self.assertEqual(ctx.exception.rule, "R18")

    def test_refund_r10_r11(self):
        ev = self.general_event()
        order = self.buy(ev, 2, email="refund@test.example")
        done = self.hub.refund(order["code"], [order["tickets"][0]["code"]], "Cannot attend")
        self.assertEqual(done["status"], "part_refunded")
        self.assertEqual(done["refunds"][0]["amount"], order["tickets"][0]["price"])      # buyer fee is not returned
        with self.assertRaises(ValidationError):
            self.hub.refund(order["code"], [order["tickets"][0]["code"]])                 # already refunded
        o2 = self.buy(ev, 1, email="late@test.example")
        self.hub.fixed_now = self.hub.parse(self.hub.event(ev["id"])["starts_at"]) - timedelta(hours=24)
        try:
            with self.assertRaises(ValidationError) as ctx:
                self.hub.refund(o2["code"])
        finally:
            self.hub.fixed_now = None
        self.assertEqual(ctx.exception.rule, "R10")

    def test_transfer_once_r13(self):
        order = self.buy(self.general_event(), 1, email="giver@test.example")
        code = order["tickets"][0]["code"]
        moved = self.hub.transfer(code, "Sam Receiver", "sam@test.example")
        self.assertEqual(moved["tickets"][0]["holder_email"], "sam@test.example")
        with self.assertRaises(ValidationError) as ctx:
            self.hub.transfer(code, "Third Person", "third@test.example")
        self.assertEqual(ctx.exception.rule, "R13")

    def test_checkin_once_r12(self):
        ev = self.general_event()
        order = self.buy(ev, 1, email="door@test.example")
        code = order["tickets"][0]["code"]
        self.assertTrue(self.hub.checkin(ev["id"], code)["ok"])
        with self.assertRaises(ValidationError) as ctx:
            self.hub.checkin(ev["id"], code)
        self.assertEqual(ctx.exception.rule, "R12")
        with self.assertRaises(ValidationError):
            self.hub.checkin(ev["id"], "TNOPE123")
        with self.assertRaises(ValidationError):      # a used ticket cannot be refunded (R11)
            self.hub.refund(order["code"], None, "", "buyer", True)

    def test_waitlist_r6(self):
        ev = self.general_event()
        with self.assertRaises(ValidationError) as ctx:
            self.hub.join_waitlist(ev["id"], None, "wait@test.example", 1)
        self.assertEqual(ctx.exception.rule, "R6")
        sold_out = next(e for e in self.hub.search()["events"] if e["left"] == 0)
        self.assertGreater(self.hub.join_waitlist(sold_out["id"], None, "wait@test.example", 2)["position"], 0)
        with self.assertRaises(ValidationError):
            self.hub.join_waitlist(sold_out["id"], None, "wait@test.example", 2)

    def test_presale_r17(self):
        ev = next(e for e in self.hub.search()["events"] if "presale" in e["tags"])
        tt = next(t for t in self.hub.event(ev["id"])["types"] if t["status"] == "presale")
        with self.assertRaises(ValidationError) as ctx:
            self.hub.hold(ev["id"], None, [{"type_id": tt["id"], "qty": 1}])
        self.assertEqual(ctx.exception.rule, "R17")
        self.assertEqual(self.hub.hold(ev["id"], None, [{"type_id": tt["id"], "qty": 1}], None, "FANCLUB26")["status"], "active")

    def test_publish_and_venue_rules_r14_r19(self):
        start = (datetime.now() + timedelta(days=200)).strftime("%Y-%m-%dT19:00")
        data = {"title": "Rule Test Show", "category": "Music", "venue_id": 4, "starts_at": start, "description": "x", "seating": "general"}
        ev = self.hub.save_event(1, data)
        with self.assertRaises(ValidationError) as ctx:
            self.hub.publish(ev["id"])
        self.assertEqual(ctx.exception.rule, "R14")
        with self.assertRaises(ValidationError) as ctx:
            self.hub.save_event(1, dict(data, title="Clash Show"))
        self.assertEqual(ctx.exception.rule, "R19")
        self.hub.save_type(ev["id"], {"name": "GA", "price": 2000, "quantity": 100})
        self.assertEqual(self.hub.publish(ev["id"])["status"], "on_sale")

    def test_capacity_r16(self):
        ev = self.general_event()
        order = self.buy(ev, 3, email="cap@test.example")
        tid = order["tickets"][0]["type_id"]
        sold = self.hub.get_type(tid)["sold"]
        with self.assertRaises(ValidationError) as ctx:
            self.hub.save_type(ev["id"], {"name": "x1", "price": 100, "quantity": sold - 1}, tid)
        self.assertEqual(ctx.exception.rule, "R16")

    def test_cancel_refunds_everyone_r15(self):
        start = (datetime.now() + timedelta(days=150)).strftime("%Y-%m-%dT19:00")
        ev = self.hub.save_event(2, {"title": "Cancel Me Live", "category": "Sports", "venue_id": 5, "starts_at": start, "description": "x"})
        self.hub.save_type(ev["id"], {"name": "GA", "price": 3000, "quantity": 40})
        self.hub.publish(ev["id"])
        order = self.buy({"id": ev["id"]}, 2, email="cancel@test.example")
        res = self.hub.cancel_event(ev["id"], "Weather")
        self.assertEqual(res["refunded_orders"], 1)
        again = self.hub.order(order["code"])
        self.assertEqual(again["status"], "refunded")
        self.assertEqual(again["refunds"][0]["amount"], order["total"])

    def test_reports_and_payouts(self):
        rep = self.hub.reports(1)
        self.assertGreater(rep["totals"]["gross"], 0)
        self.assertGreater(len(self.hub.payouts(1)["rows"]), 0)
        dash = self.hub.dashboard(1)
        self.assertEqual(len(dash["series"]), 30)


if __name__ == "__main__":
    unittest.main(verbosity=2)
