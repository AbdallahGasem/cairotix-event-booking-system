# CairoTix — Event Booking System (Prototype)

A Flask + Jinja2 + CSS prototype that implements the core flow of the
CairoTix event ticketing system for the E-Business course project.

There is **no login or signup** — every action runs as a single guest
attendee, exactly as specified in the brief.

## What's implemented

End-to-end booking flow:

1. **Browse / search** events (home) — filter by category, city, date, keyword.
2. **Event detail** — full info page with date, time, venue, capacity, ticket tiers.
3. **Seat selection** — interactive seat map (8 rows × 12 seats, VIP rows up top), live order summary.
4. **Checkout / payment** — attendee details + payment method (card / InstaPay / wallet) with validation.
5. **Confirmation** — booking + payment + tickets generated, with **real QR codes** rendered as inline SVG.
6. **My tickets** — list of bookings, jump to any single ticket, cancel a booking (releases the seats).
7. **Ticket detail** — full QR ticket page suitable for "show at the gate".

Bonus: a small **Organizer Dashboard** at `/organizer` with a live sales report (bookings, fill %, revenue per event), since the spec lists organizers as first-class actors.

## Stack

- **Flask 3** + Jinja2 templates
- **Plain CSS** in a single stylesheet (`static/css/styles.css`) — no Tailwind, no frameworks
- **`qrcode`** library for real QR codes (rendered as SVG, no external requests)
- In-memory data store (`data/store.py`) seeded with 8 events that mirror the wireframes

## Run it

```bash
cd cairotix
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000

## Project layout

```
cairotix/
├── app.py                   # Flask routes, validation, QR helper
├── data/
│   ├── __init__.py
│   └── store.py             # In-memory tables, seeding, booking lifecycle
├── requirements.txt
├── static/
│   └── css/styles.css       # Single stylesheet
└── templates/
    ├── base.html            # Layout: header / flashes / footer
    ├── _icons.html          # Inline SVG icon macros
    ├── home.html            # Hero + search + filter + event grid
    ├── event_detail.html    # Event info + ticket-tier picker
    ├── seat_selection.html  # Interactive seat map (with JS)
    ├── checkout.html        # Attendee form + payment + order summary
    ├── confirmation.html    # Success + tickets with QR codes
    ├── my_tickets.html      # All bookings for the guest user
    ├── ticket_detail.html   # Single ticket page
    ├── organizer.html       # Sales report dashboard
    └── 404.html
```

## How it maps to the system documentation

| Spec class       | Where it lives                                                  |
| ---------------- | ---------------------------------------------------------------- |
| `User / Guest`   | `data/store.GUEST_USER`                                          |
| `Event`          | `EVENTS` dict + `_make_event()` factory                          |
| `Seat`           | Generated per event by `_build_seat_grid()` (rows A–H, 12 seats) |
| `TicketTier`     | `event["tiers"]` (VIP / Standard with prices and perks)          |
| `Cart`           | Flask `session["selection:<event_id>"]`                          |
| `Booking`        | `BOOKINGS` dict, created by `create_booking()`                   |
| `Payment`        | `PAYMENTS` dict, created in the same transaction                 |
| `Ticket`         | `TICKETS` dict, generated with QR payload via `uuid.uuid4().hex` |
| `searchEvents()` | `store.list_events()`                                            |
| `bookTicket()`   | `store.create_booking()`                                         |
| `cancelBooking()`| `store.cancel_booking()` (also frees the seats)                  |
| `viewTicket()`   | `/ticket/<id>` route + `ticket_detail.html`                      |
| `viewSalesReport()` | `/organizer` + `organizer_report()`                           |

## Validation

The booking pipeline guards against:

- selecting a seat that doesn't exist or is already booked;
- empty selections (you can't reach checkout with no seats);
- invalid payment input (missing name, malformed email, non-numeric card / CVV).

Cancelling a booking flips its status, marks its tickets cancelled, **and** flips the seats back to `available` — so re-selecting them works.
