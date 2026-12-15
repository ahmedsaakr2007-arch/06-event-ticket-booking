# Gatepass - Event Ticket Booking

## Hosted demo
Live at https://gatepass-beta-six.vercel.app/ - no install.
The hosted demo seeds its database per instance, so it shows the screens with made-up
data and keeps your own choices in your browser.
The preview ends at the basket: no seat hold, no checkout, no payment.
Running it locally gives the desktop window and a real SQLite file in the project folder.
Every event, seat and price in the demo is invented.

Python desktop app for selling tickets to events: browse the events on sale, choose a ticket tier or pick seats on the map, hold the tickets for eight minutes while you pay at the demo checkout, and run the sales side from the organiser console. Python 3.10+ and the standard library only, with pywebview optional for the app window and SQLite for the data.

Demo data is created on first run. Every event, name and order in it is made up.

## Screens

![Event list](screenshots/event-list.png)

The event list: every event on sale, with the sold-out and "selling fast" cards.

![Ticket selection](screenshots/ticket-selection.png)

Ticket selection: ticket tiers on the left, the seat map for reserved events, and the running total on the right. Step 1 of 3.

![Checkout](screenshots/checkout.png)

Details and payment, step 2 of 3: who the tickets are for, the payment method and the running total. The demo checkout asks for no card details.

![Confirmation](screenshots/confirmation.png)

The confirmation screen after checkout: the order code, the tickets and the total paid. Step 3 of 3.

![Event list at 390 wide](screenshots/event-list-390.png)

The same event list at 390 wide: the filters stack into one column and the nav scrolls sideways.

---

## Desktop window

`python app.py` opens the app in a window of its own, never in a browser tab:

1. **pywebview** - a real desktop window (WebView2 on Windows). Install it once with
   `pip install pywebview`. The app still runs without it.
2. **Microsoft Edge or Google Chrome in app mode** - a window with no tabs and no
   address bar, used when pywebview is not installed.
3. **Your default browser** - the last resort, so the app always opens.

The server picks a free port every time, so all the projects can run at the same
time. Closing the window stops the server.

| Switch | What it does |
|---|---|
| `python app.py` | open the app window (the normal way) |
| `python app.py --browser` | use the default browser instead of a window |
| `python app.py --no-window` | serve only, open nothing (tests, servers) |
| `python app.py --check` | build everything and exit |

Building the .exe with auto-py-to-exe: **One File**, **Window Based**, Script
Location `app.py`, Additional Files `web` -> `web` and `data` -> `data`, an icon of your own
(this repository does not ship one), and in Advanced -> Hidden Imports add `webview`,
`webview.platforms.winforms`, `webview.platforms.edgechromium`, `clr` and
`clr_loader`. PyInstaller's bundled hooks then copy the WebView2 and .NET files
by themselves.

## Diagrams

The four design diagrams for the project, drawn before the build, are in `docs/`:

![Use case diagram](docs/01-use-case-diagram.png)
![Activity diagram](docs/02-activity-diagram.png)
![Sequence diagram](docs/03-sequence-diagram.png)
![Data flow diagram](docs/04-data-flow-diagram.png)
