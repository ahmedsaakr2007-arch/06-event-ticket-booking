"""Shared base of the logic tier: clock, money rules, validation, event lookups.

Business rules (R1-R20) live next to the code that enforces them:
  R1  a seat or ticket is sold once        R2  a hold lasts 8 minutes        R3  at most 8 tickets per order
  R4  at most 12 tickets per buyer per event   R5  ticket types sell only inside their sale window
  R6  sold out types take a waitlist       R7  promo codes have a window, a cap and a minimum
  R8  buyer fee 10% + 1.50 per paid ticket (capped at 25% of the price)    R9  free tickets carry no fee
  R10 refunds close 48 hours before the show (the buyer fee is not returned)   R11 a used ticket cannot be refunded
  R12 a ticket checks in once              R13 a ticket transfers once       R14 publishing needs a venue and a ticket type
  R15 cancelling an event refunds every order in full   R16 capacity cannot drop below tickets sold
  R17 presale types need the presale code  R18 age limits are checked at checkout   R19 a venue hosts one event at a time
  R20 emails must be valid
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta
from typing import Any

from data.database import Database
from logic.exceptions import ValidationError

HOLD_MINUTES = 8
MAX_PER_ORDER = 8
MAX_PER_BUYER = 12
FEE_PCT = 10
FEE_FLAT = 150
REFUND_CLOSE_HOURS = 48
PLATFORM_PCT = 5
PLATFORM_FLAT = 30
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
FMT = "%Y-%m-%dT%H:%M"
CATEGORIES = ["Music", "Sports", "Comedy", "Theatre", "Festival", "Conference", "Workshop", "Family"]


class Base:
    def __init__(self, db: Database):
        self.db = db
        self.fixed_now: datetime | None = None

    # ------------------------------------------------------------ clock and ids
    def now(self) -> datetime:
        return self.fixed_now or datetime.now().replace(second=0, microsecond=0)

    def now_s(self) -> str:
        return self.now().strftime(FMT)

    def stamp(self) -> str:
        return (self.fixed_now or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S")

    @staticmethod
    def parse(s: str) -> datetime:
        try:
            return datetime.strptime(s[:16], FMT)
        except (ValueError, TypeError):
            raise ValidationError("Use a date and time like 2027-03-05T20:00", "R20") from None

    def new_code(self, prefix: str, table: str) -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        while True:
            code = prefix + "".join(secrets.choice(alphabet) for _ in range(7))
            if not self.db.value(f"SELECT 1 FROM {table} WHERE code = ?", [code], 0):
                return code

    def log(self, actor: str, action: str, detail: str = "") -> None:
        self.db.insert("activity_log", {"at": self.stamp(), "actor": actor, "action": action, "detail": detail})

    # ------------------------------------------------------------ validation
    def need(self, cond: bool, message: str, rule: str | None = None) -> None:
        if not cond:
            raise ValidationError(message, rule)

    def check_email(self, email: str) -> str:
        email = (email or "").strip().lower()
        self.need(bool(EMAIL_RE.match(email)), "Enter a valid email address.", "R20")
        return email

    def get_event(self, event_id: int) -> dict[str, Any]:
        ev = self.db.row("SELECT * FROM events WHERE id = ?", [event_id])
        self.need(ev is not None, "That event does not exist.")
        assert ev is not None
        return ev

    def get_type(self, type_id: int) -> dict[str, Any]:
        tt = self.db.row("SELECT * FROM ticket_types WHERE id = ?", [type_id])
        self.need(tt is not None, "That ticket type does not exist.")
        assert tt is not None
        return tt

    def get_order(self, code: str) -> dict[str, Any]:
        o = self.db.row("SELECT * FROM orders WHERE code = ? OR id = ?", [str(code).upper(), _int(code, -1)])
        self.need(o is not None, "Order not found.")
        assert o is not None
        return o

    # ------------------------------------------------------------ money rules
    @staticmethod
    def fee_for(price: int) -> int:
        """R8 and R9: the buyer service fee for one ticket."""
        if price <= 0:
            return 0
        return min(round(price * FEE_PCT / 100) + FEE_FLAT, round(price * 0.25))

    @staticmethod
    def platform_fee(gross: int, tickets: int) -> int:
        return 0 if gross <= 0 else round(gross * PLATFORM_PCT / 100) + PLATFORM_FLAT * tickets

    def release_expired(self) -> int:
        """R2: holds older than 8 minutes give their seats back."""
        stale = self.db.rows("SELECT id FROM holds WHERE status = 'active' AND expires_at < ?", [self.stamp()])
        for h in stale:
            self.db.run("UPDATE event_seats SET status = 'free', hold_id = NULL WHERE hold_id = ? AND status = 'held'", [h["id"]])
            self.db.run("UPDATE holds SET status = 'expired' WHERE id = ?", [h["id"]])
        return len(stale)

    def held_qty(self, type_id: int) -> int:
        return int(self.db.value("SELECT SUM(i.qty) FROM hold_items i JOIN holds h ON h.id = i.hold_id WHERE i.type_id = ? AND h.status = 'active' AND h.expires_at >= ?",
                                 [type_id, self.stamp()], 0))

    def event_state(self, ev: dict[str, Any]) -> str:
        """draft, upcoming, on_sale, sold_out, live, past, cancelled."""
        if ev["status"] in ("draft", "cancelled"):
            return str(ev["status"])
        now = self.now()
        start = self.parse(ev["starts_at"])
        end = self.parse(ev["ends_at"]) if ev["ends_at"] else start + timedelta(hours=3)
        if now > end:
            return "past"
        if start <= now <= end:
            return "live"
        if ev["sales_start"] and now < self.parse(ev["sales_start"]):
            return "upcoming"
        left = self.db.value("SELECT SUM(quantity - sold) FROM ticket_types WHERE event_id = ? AND hidden = 0", [ev["id"]], 0)
        return "sold_out" if left <= 0 else "on_sale"


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
