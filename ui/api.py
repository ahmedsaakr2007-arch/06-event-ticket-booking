"""UI tier: the JSON actions the web page calls. Each one is a thin wrapper over GatepassHub."""

from __future__ import annotations

from typing import Any, Callable

from logic.hub import GatepassHub


def _int(value: Any, default: int | None = None) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def build_routes(hub: GatepassHub) -> dict[str, Callable[[dict, dict], Any]]:
    def cid(q: dict, b: dict) -> int | None:
        return _int(q.get("cid", b.get("cid")))

    def org(q: dict, b: dict) -> int:
        return _int(q.get("org", b.get("org")), 1) or 1

    def search(q: dict, b: dict) -> Any:
        return hub.search(q.get("q", ""), q.get("category", ""), q.get("city", ""), q.get("start", ""), q.get("end", ""), _int(q.get("max_price"), 0) or 0,
                          q.get("sort", "date"), q.get("free") == "1", cid(q, b), q.get("past") == "1")

    def hold(q: dict, b: dict) -> Any:
        return hub.hold(int(b["event_id"]), cid(q, b), b.get("items", []), [int(s) for s in b.get("seat_ids", [])], b.get("presale_code", ""))

    def checkout(q: dict, b: dict) -> Any:
        return hub.checkout(b["token"], b.get("name", ""), b.get("email", ""), b.get("method", "card"), b.get("promo", ""), bool(b.get("age_ok")), cid(q, b), b.get("presale_code", ""))

    return {
        # fan site
        "/api/home": lambda q, b: hub.home(cid(q, b)),
        "/api/search": search,
        "/api/event": lambda q, b: hub.event(int(q["id"]), cid(q, b)),
        "/api/seatmap": lambda q, b: hub.seatmap(int(q["event_id"])),
        "/api/seats": lambda q, b: hub.seats(int(q["event_id"]), int(q["section_id"])),
        "/api/categories": lambda q, b: hub.categories(),
        "/api/favorite": lambda q, b: hub.toggle_favorite(int(b["cid"]), int(b["event_id"])),
        "/api/favorites": lambda q, b: hub.favorites(int(q["cid"])),
        "/api/hold": hold,
        "/api/hold/info": lambda q, b: hub.hold_info(q["token"], q.get("promo", "")),
        "/api/hold/release": lambda q, b: hub.release(b["token"]),
        "/api/checkout": checkout,
        "/api/my": lambda q, b: hub.my_orders(int(q["cid"])),
        "/api/order": lambda q, b: hub.order(q["code"]),
        "/api/refund": lambda q, b: hub.refund(b["code"], b.get("tickets"), b.get("reason", "")),
        "/api/transfer": lambda q, b: hub.transfer(b["ticket"], b.get("name", ""), b.get("email", "")),
        "/api/waitlist/join": lambda q, b: hub.join_waitlist(int(b["event_id"]), _int(b.get("type_id")), b.get("email", ""), _int(b.get("qty"), 1) or 1, cid(q, b)),
        "/api/waitlist": lambda q, b: hub.my_waitlist(int(q["cid"])),
        "/api/review": lambda q, b: hub.add_review(int(b["event_id"]), int(b["cid"]), int(b.get("rating", 5)), b.get("text", "")),
        "/api/customers": lambda q, b: hub.customers(),
        "/api/customer": lambda q, b: hub.customer(int(q["cid"])),
        # organizer console
        "/api/organizers": lambda q, b: hub.organizers(),
        "/api/org/dashboard": lambda q, b: hub.dashboard(org(q, b)),
        "/api/org/events": lambda q, b: hub.org_events(org(q, b), q.get("status", "")),
        "/api/org/manage": lambda q, b: hub.manage(int(q["id"])),
        "/api/org/event/save": lambda q, b: hub.save_event(org(q, b), b, _int(b.get("id"))),
        "/api/org/event/publish": lambda q, b: hub.publish(int(b["id"]), b.get("publish", True)),
        "/api/org/event/cancel": lambda q, b: hub.cancel_event(int(b["id"]), b.get("reason", "")),
        "/api/org/event/duplicate": lambda q, b: hub.duplicate(int(b["id"])),
        "/api/org/type/save": lambda q, b: hub.save_type(int(b["event_id"]), b, _int(b.get("id"))),
        "/api/org/type/delete": lambda q, b: hub.delete_type(int(b["id"])),
        "/api/org/promos": lambda q, b: hub.promos(org(q, b)),
        "/api/org/promo/save": lambda q, b: hub.save_promo(org(q, b), b),
        "/api/org/promo/toggle": lambda q, b: hub.toggle_promo(int(b["id"])),
        "/api/org/attendees": lambda q, b: hub.attendees(int(q["event_id"]), q.get("q", ""), q.get("status", "")),
        "/api/org/checkin": lambda q, b: hub.checkin(int(b["event_id"]), b.get("code", ""), b.get("gate", "A"), b.get("staff", "Door team")),
        "/api/org/checkin/stats": lambda q, b: hub.checkin_stats(int(q["event_id"])),
        "/api/org/orders": lambda q, b: hub.org_orders(org(q, b), _int(q.get("event_id"), 0) or 0, q.get("q", ""), q.get("status", "")),
        "/api/org/refund": lambda q, b: hub.refund(b["code"], b.get("tickets"), b.get("reason", "Organizer refund"), "organizer", True),
        "/api/org/issue": lambda q, b: hub.issue(int(b["event_id"]), int(b["type_id"]), b.get("name", ""), b.get("email", ""), _int(b.get("qty"), 1) or 1, b.get("channel", "comp")),
        "/api/org/seats/block": lambda q, b: hub.block_seats(int(b["event_id"]), [int(s) for s in b.get("seat_ids", [])], bool(b.get("block", True))),
        "/api/org/reports": lambda q, b: hub.reports(org(q, b)),
        "/api/org/payouts": lambda q, b: hub.payouts(org(q, b)),
        "/api/org/venues": lambda q, b: hub.venues(),
        "/api/org/team": lambda q, b: hub.team(org(q, b)),
        "/api/org/team/add": lambda q, b: hub.add_member(org(q, b), b.get("name", ""), b.get("email", ""), b.get("role", "scanner")),
        "/api/org/activity": lambda q, b: hub.activity(),
    }
