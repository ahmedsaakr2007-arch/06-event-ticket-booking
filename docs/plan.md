# Plan (Gatepass, event ticket booking)

## Users
| User | What they do |
| --- | --- |
| Fan | Finds events, picks seats on a map, pays inside an 8 minute hold, keeps tickets with a QR code, transfers or refunds them, joins waitlists, saves events, writes reviews |
| Organizer | Creates and publishes events, sets ticket types, presales and promo codes, follows sales live, issues comps, refunds, sees payouts, manages the team |
| Door scanner | Scans tickets at the gate; each ticket checks in once |

## Look
Two products in one app, each modelled on a real system. The fan site follows Ticketmaster: black pearl #1F262D header, azure #026CDF actions, white cards, category strip, big hero and a seat map with price colours. The organizer console follows Eventbrite: a white sidebar on a whisper #F8F7FA page, orange #D1410C actions, slate #39364F text, flamingo #F05537 brand. Dark mode uses midnight purple (organizer) and charcoal (fan). Light backgrounds always carry dark text and dark backgrounds light text.

## Rules (R1-R20)
See README section 3. Enforced in logic/core.py, catalog.py, booking.py and organizer.py, covered by tests/test_hub.py.

## Data (23 tables)
meta, settings, organizers, team_members, venues, sections, events, ticket_types, event_seats, customers, promos, holds, hold_items, orders, tickets, waitlist, checkins, transfers, refunds, reviews, favorites, payouts, activity_log.

## Demo data
First run builds 35 events (upcoming and past) in 8 categories at several venues with seated sections, about 4,300 orders, 10,600 tickets, 6,600 seats, promo codes, waitlists, reviews, check-ins and payouts.

## Pages
Fan: Discover, Browse and filter, Event (seat map, tickets, reviews), Checkout, My tickets, Order, Saved. Organizer: Dashboard, Events, New and Edit event, Event manager (overview, tickets, promos, attendees, waitlist), Door check-in, Orders, Promo codes, Reports, Payouts, Venues, Team, Activity.
