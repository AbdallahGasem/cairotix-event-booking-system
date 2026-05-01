"""
CairoTix in-memory data store.

This module simulates a database for the prototype.  It mirrors the ERD
from the project document (User, Event, TicketType, Seat, Booking,
Payment, Ticket, Cart) but holds everything in process memory so we
can run the prototype without a real database.

Each model is exposed as a plain dictionary list (or dict) so the
templates can iterate over the data with no extra translation.
"""

from datetime import datetime, timedelta
from itertools import count
import threading
import uuid

# ---------------------------------------------------------------------------
# ID generators (thread-safe-ish for the prototype)
# ---------------------------------------------------------------------------
_lock = threading.Lock()
_event_id = count(1)
_booking_id = count(1)
_payment_id = count(1)
_ticket_id = count(1)


def _new_id(counter):
    with _lock:
        return next(counter)


# ---------------------------------------------------------------------------
# In-memory tables
# ---------------------------------------------------------------------------
EVENTS = {}
BOOKINGS = {}
PAYMENTS = {}
TICKETS = {}

# A "guest" user since we have no login flow.  My Tickets uses this.
GUEST_USER = {
    "user_id": "guest-001",
    "name": "Guest Attendee",
    "email": "guest@cairotix.local",
    "role": "attendee",
}

CATEGORIES = ["All", "Music", "Conference", "Comedy", "Sports", "Art", "Food"]


# ---------------------------------------------------------------------------
# Factory helpers
# ---------------------------------------------------------------------------
def _build_seat_grid(rows="ABCDEFGH", per_row=12, vip_rows=("A", "B")):
    """Return a list of seat dicts for the venue."""
    seats = []
    for row in rows:
        for n in range(1, per_row + 1):
            seats.append(
                {
                    "id": f"{row}{n}",
                    "row": row,
                    "number": n,
                    "tier": "VIP" if row in vip_rows else "Standard",
                    "status": "available",  # available | booked
                }
            )
    return seats


def _make_event(
    name,
    category,
    date,
    start_time,
    end_time,
    venue,
    city,
    capacity,
    description,
    tiers,
    accent,
    booked_seat_ids=(),
):
    """Create a new event dict and register it."""
    eid = _new_id(_event_id)
    seats = _build_seat_grid()
    booked = set(booked_seat_ids)
    for seat in seats:
        if seat["id"] in booked:
            seat["status"] = "booked"

    event = {
        "id": eid,
        "name": name,
        "category": category,
        "date": date,                         # python date
        "start_time": start_time,             # str eg "7:00 PM"
        "end_time": end_time,
        "venue": venue,
        "city": city,
        "capacity": capacity,
        "description": description,
        "tiers": tiers,                       # list of {name, price, perks, left}
        "seats": seats,
        "accent": accent,                     # gradient pair for the card image
        "organizer": "CairoTix Productions",
    }
    EVENTS[eid] = event
    return event


# ---------------------------------------------------------------------------
# Seed data
# ---------------------------------------------------------------------------
def _seed():
    if EVENTS:
        return

    today = datetime(2026, 5, 1).date()

    _make_event(
        name="Summer Music Festival",
        category="Music",
        date=today + timedelta(days=45),
        start_time="7:00 PM",
        end_time="11:00 PM",
        venue="Cairo Stadium",
        city="Cairo",
        capacity="5,000 People",
        description=(
            "Join us for an unforgettable night of music featuring top artists from "
            "around the region. This outdoor festival will showcase multiple genres "
            "including rock, pop, and electronic music.\n\n"
            "Food and beverage vendors will be available throughout the venue. Gates "
            "open at 6:00 PM. Don't miss this spectacular event!"
        ),
        tiers=[
            {"name": "VIP", "price": 800, "perks": ["Priority seating", "Complimentary drink"], "left": 24},
            {"name": "Standard", "price": 500, "perks": ["General admission"], "left": 72},
        ],
        accent=("#4F46E5", "#7C3AED"),
        booked_seat_ids=("A1", "A2", "C7", "D11", "F4", "G9", "H1", "H12"),
    )

    _make_event(
        name="Tech Conference 2026",
        category="Conference",
        date=today + timedelta(days=80),
        start_time="9:00 AM",
        end_time="5:00 PM",
        venue="Smart Village",
        city="Giza",
        capacity="1,200 People",
        description=(
            "A full-day conference exploring the future of AI, cloud, and the modern "
            "developer stack.  Speakers from across MENA share product stories, "
            "research, and hands-on workshops.\n\n"
            "Lunch and refreshments are included for all attendees."
        ),
        tiers=[
            {"name": "VIP", "price": 2000, "perks": ["Front-row seat", "Speaker meet & greet", "Lunch"], "left": 24},
            {"name": "Standard", "price": 1200, "perks": ["General admission", "Lunch"], "left": 72},
        ],
        accent=("#0EA5E9", "#2563EB"),
        booked_seat_ids=("B5", "B6", "E2", "E3"),
    )

    _make_event(
        name="Comedy Night Live",
        category="Comedy",
        date=today + timedelta(days=4),
        start_time="9:00 PM",
        end_time="11:30 PM",
        venue="Cairo Opera House",
        city="Cairo",
        capacity="800 People",
        description=(
            "An evening with the funniest comedians in town. Expect stand-up, "
            "improv, and a few surprise guests.  Doors open at 8:30 PM."
        ),
        tiers=[
            {"name": "VIP", "price": 600, "perks": ["Front section", "Drink voucher"], "left": 24},
            {"name": "Standard", "price": 300, "perks": ["General admission"], "left": 72},
        ],
        accent=("#F59E0B", "#EF4444"),
        booked_seat_ids=("A11", "A12", "B11", "B12"),
    )

    _make_event(
        name="Egypt vs. Morocco — Friendly",
        category="Sports",
        date=today + timedelta(days=60),
        start_time="8:00 PM",
        end_time="10:00 PM",
        venue="Borg El Arab Stadium",
        city="Alexandria",
        capacity="40,000 People",
        description=(
            "International friendly match between Egypt and Morocco.  Bring your "
            "scarf and your voice — the gates open at 6:00 PM."
        ),
        tiers=[
            {"name": "VIP", "price": 1500, "perks": ["Covered seating", "Snacks"], "left": 24},
            {"name": "Standard", "price": 200, "perks": ["General admission"], "left": 72},
        ],
        accent=("#10B981", "#059669"),
        booked_seat_ids=("C5", "C6", "D5", "D6"),
    )

    _make_event(
        name="Modern Art Exhibition",
        category="Art",
        date=today + timedelta(days=9),
        start_time="10:00 AM",
        end_time="8:00 PM",
        venue="Cairo Opera Gallery",
        city="Cairo",
        capacity="500 People",
        description=(
            "A curated showcase of contemporary Egyptian artists exploring identity, "
            "the city, and the desert.  Guided tours every hour."
        ),
        tiers=[
            {"name": "VIP", "price": 350, "perks": ["Guided tour", "Catalog"], "left": 24},
            {"name": "Standard", "price": 150, "perks": ["General admission"], "left": 72},
        ],
        accent=("#EC4899", "#8B5CF6"),
        booked_seat_ids=("A7", "A8"),
    )

    _make_event(
        name="Foodies Festival",
        category="Food",
        date=today + timedelta(days=14),
        start_time="12:00 PM",
        end_time="11:00 PM",
        venue="Al-Azhar Park",
        city="Cairo",
        capacity="3,000 People",
        description=(
            "Taste your way through dozens of food trucks, bakeries, and chefs.  "
            "Live cooking demos throughout the day, plus a kids zone."
        ),
        tiers=[
            {"name": "VIP", "price": 250, "perks": ["Tasting passport", "Reserved table"], "left": 24},
            {"name": "Standard", "price": 100, "perks": ["General admission"], "left": 72},
        ],
        accent=("#F97316", "#DC2626"),
        booked_seat_ids=("F7", "F8", "G7", "G8"),
    )

    _make_event(
        name="Jazz Under the Stars",
        category="Music",
        date=today + timedelta(days=65),
        start_time="8:00 PM",
        end_time="11:00 PM",
        venue="Cairo Jazz Club",
        city="Cairo",
        capacity="600 People",
        description=(
            "An intimate jazz evening featuring a rotating set of local and "
            "international musicians.  Light refreshments served throughout."
        ),
        tiers=[
            {"name": "VIP", "price": 700, "perks": ["Front table", "Reserved bottle service"], "left": 24},
            {"name": "Standard", "price": 400, "perks": ["General admission"], "left": 72},
        ],
        accent=("#1E40AF", "#7C3AED"),
        booked_seat_ids=("A3", "A4", "B3", "B4"),
    )

    _make_event(
        name="Standup Comedy Showcase",
        category="Comedy",
        date=today + timedelta(days=52),
        start_time="9:30 PM",
        end_time="11:30 PM",
        venue="Garden City Theatre",
        city="Cairo",
        capacity="400 People",
        description=(
            "Eight comedians, sixty minutes, no filter.  An open-mic style night "
            "hosted by some of the country's brightest comedy voices."
        ),
        tiers=[
            {"name": "VIP", "price": 500, "perks": ["Front row", "Drink voucher"], "left": 24},
            {"name": "Standard", "price": 250, "perks": ["General admission"], "left": 72},
        ],
        accent=("#A855F7", "#6366F1"),
        booked_seat_ids=("C1", "C2"),
    )


_seed()


# ---------------------------------------------------------------------------
# Query helpers (used by the routes / templates)
# ---------------------------------------------------------------------------
def list_events(*, query=None, category=None, city=None, date=None):
    """Return events filtered by the supplied criteria."""
    results = list(EVENTS.values())
    if query:
        q = query.strip().lower()
        results = [
            e
            for e in results
            if q in e["name"].lower()
            or q in e["venue"].lower()
            or q in e["category"].lower()
            or q in e["city"].lower()
        ]
    if category and category != "All":
        results = [e for e in results if e["category"] == category]
    if city:
        results = [e for e in results if e["city"].lower() == city.lower()]
    if date:
        results = [e for e in results if e["date"].isoformat() == date]
    results.sort(key=lambda e: e["date"])
    return results


def get_event(event_id):
    return EVENTS.get(int(event_id))


def get_seats(event_id):
    e = get_event(event_id)
    if not e:
        return []
    return e["seats"]


def find_seat(event_id, seat_id):
    e = get_event(event_id)
    if not e:
        return None
    for s in e["seats"]:
        if s["id"] == seat_id:
            return s
    return None


def cities():
    return sorted({e["city"] for e in EVENTS.values()})


# ---------------------------------------------------------------------------
# Booking lifecycle
# ---------------------------------------------------------------------------
BOOKING_FEE = 50  # EGP per booking (matches wireframe)


def calculate_total(event, seat_ids):
    """Return (subtotal, fee, total) given an event and the seats picked."""
    seat_lookup = {s["id"]: s for s in event["seats"]}
    tier_prices = {t["name"]: t["price"] for t in event["tiers"]}
    subtotal = 0
    for sid in seat_ids:
        seat = seat_lookup.get(sid)
        if not seat:
            continue
        subtotal += tier_prices.get(seat["tier"], 0)
    return subtotal, BOOKING_FEE, subtotal + BOOKING_FEE


def create_booking(event_id, seat_ids, attendee_name, attendee_email, payment_method):
    """Run the full booking-create -> payment -> ticket-issue flow."""
    event = get_event(event_id)
    if not event:
        raise ValueError("Event not found")

    # 1. Validate seats are still available + lock them
    seat_lookup = {s["id"]: s for s in event["seats"]}
    for sid in seat_ids:
        seat = seat_lookup.get(sid)
        if not seat:
            raise ValueError(f"Seat {sid} does not exist")
        if seat["status"] != "available":
            raise ValueError(f"Seat {sid} is no longer available")

    subtotal, fee, total = calculate_total(event, seat_ids)

    # 2. Create the Booking
    bid = _new_id(_booking_id)
    booking = {
        "id": bid,
        "event_id": event_id,
        "user_id": GUEST_USER["user_id"],
        "attendee_name": attendee_name,
        "attendee_email": attendee_email,
        "seat_ids": list(seat_ids),
        "subtotal": subtotal,
        "fee": fee,
        "total": total,
        "status": "confirmed",
        "created_at": datetime.now(),
    }
    BOOKINGS[bid] = booking

    # 3. Create the Payment
    pid = _new_id(_payment_id)
    payment = {
        "id": pid,
        "booking_id": bid,
        "amount": total,
        "method": payment_method,
        "status": "completed",
        "created_at": datetime.now(),
    }
    PAYMENTS[pid] = payment
    booking["payment_id"] = pid

    # 4. Mark seats booked + issue tickets
    ticket_ids = []
    for sid in seat_ids:
        seat_lookup[sid]["status"] = "booked"
        tid = _new_id(_ticket_id)
        TICKETS[tid] = {
            "id": tid,
            "booking_id": bid,
            "event_id": event_id,
            "seat_id": sid,
            "qr_code": uuid.uuid4().hex,  # what we encode in the QR
            "status": "active",  # active | used | cancelled
            "issued_at": datetime.now(),
        }
        ticket_ids.append(tid)
    booking["ticket_ids"] = ticket_ids
    return booking


def cancel_booking(booking_id):
    booking = BOOKINGS.get(int(booking_id))
    if not booking:
        return False
    if booking["status"] == "cancelled":
        return True
    booking["status"] = "cancelled"
    event = EVENTS.get(booking["event_id"])
    if event:
        seat_lookup = {s["id"]: s for s in event["seats"]}
        for sid in booking["seat_ids"]:
            if sid in seat_lookup:
                seat_lookup[sid]["status"] = "available"
    for tid in booking.get("ticket_ids", []):
        if tid in TICKETS:
            TICKETS[tid]["status"] = "cancelled"
    return True


def get_booking(booking_id):
    return BOOKINGS.get(int(booking_id))


def get_ticket(ticket_id):
    return TICKETS.get(int(ticket_id))


def list_user_bookings(user_id=None):
    user_id = user_id or GUEST_USER["user_id"]
    rows = [b for b in BOOKINGS.values() if b["user_id"] == user_id]
    rows.sort(key=lambda b: b["created_at"], reverse=True)
    return rows


def list_user_tickets(user_id=None):
    user_id = user_id or GUEST_USER["user_id"]
    bookings = list_user_bookings(user_id)
    tickets = []
    for b in bookings:
        for tid in b.get("ticket_ids", []):
            t = TICKETS.get(tid)
            if t:
                tickets.append(t)
    return tickets


# ---------------------------------------------------------------------------
# Organizer report (bonus: backed by the same data)
# ---------------------------------------------------------------------------
def organizer_report():
    """Aggregate ticket-sales information per event."""
    rows = []
    for event in EVENTS.values():
        bookings = [b for b in BOOKINGS.values() if b["event_id"] == event["id"] and b["status"] == "confirmed"]
        seats_sold = sum(len(b["seat_ids"]) for b in bookings)
        revenue = sum(b["subtotal"] for b in bookings)
        capacity_seats = len(event["seats"])
        rows.append(
            {
                "event": event,
                "bookings": len(bookings),
                "seats_sold": seats_sold,
                "capacity": capacity_seats,
                "revenue": revenue,
                "fill_pct": int((seats_sold / capacity_seats) * 100) if capacity_seats else 0,
            }
        )
    rows.sort(key=lambda r: r["event"]["date"])
    return rows
