"""
CairoTix — Flask + Jinja2 prototype for the E-Business course project.

This is a single-file Flask application that wires together every screen
shown in the wireframes:

    Home  ->  Event detail  ->  Seat selection  ->  Checkout  ->
    Payment  ->  Confirmation  ->  My Tickets / Ticket detail

There is no login or signup (per the brief). All actions happen on
behalf of a single guest attendee, and per-user state (selected seats,
checkout draft) lives in the Flask session.
"""

import base64
import io
from datetime import datetime

import qrcode
import qrcode.image.svg
from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from data import store

app = Flask(__name__)
app.secret_key = "cairotix-prototype-secret"  # dev only


# ---------------------------------------------------------------------------
# Template helpers
# ---------------------------------------------------------------------------
@app.context_processor
def inject_globals():
    return {
        "categories": store.CATEGORIES,
        "now": datetime.now(),
        "guest": store.GUEST_USER,
    }


@app.template_filter("egp")
def fmt_egp(value):
    try:
        return f"{int(round(float(value))):,} EGP"
    except (TypeError, ValueError):
        return f"{value} EGP"


@app.template_filter("nice_date")
def nice_date(value):
    if not value:
        return ""
    return value.strftime("%b %d, %Y")


@app.template_filter("long_date")
def long_date(value):
    if not value:
        return ""
    return value.strftime("%B %d, %Y")


def _selection_key(event_id):
    """Session key for the seats this guest currently has selected."""
    return f"selection:{event_id}"


def _get_selection(event_id):
    return session.get(_selection_key(event_id), [])


def _set_selection(event_id, seat_ids):
    session[_selection_key(event_id)] = list(dict.fromkeys(seat_ids))  # dedupe, keep order
    session.modified = True


def _clear_selection(event_id):
    session.pop(_selection_key(event_id), None)
    session.modified = True


# ---------------------------------------------------------------------------
# Home / browse / search
# ---------------------------------------------------------------------------
@app.route("/")
def home():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "All")
    city = request.args.get("city", "").strip()
    date = request.args.get("date", "").strip()
    events = store.list_events(query=query, category=category, city=city, date=date)
    return render_template(
        "home.html",
        events=events,
        query=query,
        active_category=category,
        active_city=city,
        active_date=date,
        cities=store.cities(),
    )


# ---------------------------------------------------------------------------
# Event detail
# ---------------------------------------------------------------------------
@app.route("/event/<int:event_id>")
def event_detail(event_id):
    event = store.get_event(event_id)
    if not event:
        abort(404)
    selection = _get_selection(event_id)
    return render_template("event_detail.html", event=event, selection=selection)


# ---------------------------------------------------------------------------
# Seat selection
# ---------------------------------------------------------------------------
@app.route("/event/<int:event_id>/seats", methods=["GET", "POST"])
def seat_selection(event_id):
    event = store.get_event(event_id)
    if not event:
        abort(404)

    if request.method == "POST":
        seat_ids = request.form.getlist("seats")
        # Validate each seat is real and not already booked
        valid = []
        for sid in seat_ids:
            seat = store.find_seat(event_id, sid)
            if seat and seat["status"] == "available":
                valid.append(sid)
        _set_selection(event_id, valid)
        if not valid:
            flash("Pick at least one available seat to continue.", "error")
            return redirect(url_for("seat_selection", event_id=event_id))
        return redirect(url_for("checkout", event_id=event_id))

    selection = _get_selection(event_id)

    # Group seats into rows (preserving insert order: A, B, C, ...)
    rows = {}
    for seat in event["seats"]:
        rows.setdefault(seat["row"], []).append(seat)

    return render_template(
        "seat_selection.html",
        event=event,
        rows=rows,
        selection=selection,
    )


@app.route("/event/<int:event_id>/seats/clear", methods=["POST"])
def clear_seats(event_id):
    _clear_selection(event_id)
    return redirect(url_for("seat_selection", event_id=event_id))


# ---------------------------------------------------------------------------
# Checkout / payment
# ---------------------------------------------------------------------------
@app.route("/event/<int:event_id>/checkout", methods=["GET", "POST"])
def checkout(event_id):
    event = store.get_event(event_id)
    if not event:
        abort(404)
    selection = _get_selection(event_id)
    if not selection:
        flash("Your selection is empty. Pick some seats first.", "error")
        return redirect(url_for("seat_selection", event_id=event_id))

    subtotal, fee, total = store.calculate_total(event, selection)

    # Group selection by tier so the order summary mirrors the wireframe.
    seat_lookup = {s["id"]: s for s in event["seats"]}
    by_tier = {}
    for sid in selection:
        seat = seat_lookup[sid]
        bucket = by_tier.setdefault(seat["tier"], {"count": 0, "seats": [], "price": 0})
        bucket["count"] += 1
        bucket["seats"].append(sid)
    for tier in event["tiers"]:
        if tier["name"] in by_tier:
            by_tier[tier["name"]]["price"] = tier["price"]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        method = request.form.get("payment_method", "card")
        card_number = request.form.get("card_number", "").replace(" ", "")

        errors = []
        if not name:
            errors.append("Please enter your full name.")
        if not email or "@" not in email:
            errors.append("Please enter a valid email address.")
        if method == "card":
            if not card_number.isdigit() or len(card_number) < 12:
                errors.append("Please enter a valid card number (digits only).")
            cvv = request.form.get("cvv", "")
            if not cvv.isdigit() or len(cvv) not in (3, 4):
                errors.append("Please enter a valid CVV.")

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template(
                "checkout.html",
                event=event,
                selection=selection,
                by_tier=by_tier,
                subtotal=subtotal,
                fee=fee,
                total=total,
                form=request.form,
            )

        try:
            booking = store.create_booking(
                event_id=event_id,
                seat_ids=selection,
                attendee_name=name,
                attendee_email=email,
                payment_method=method,
            )
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("seat_selection", event_id=event_id))

        _clear_selection(event_id)
        return redirect(url_for("confirmation", booking_id=booking["id"]))

    return render_template(
        "checkout.html",
        event=event,
        selection=selection,
        by_tier=by_tier,
        subtotal=subtotal,
        fee=fee,
        total=total,
        form={},
    )


# ---------------------------------------------------------------------------
# Confirmation + tickets
# ---------------------------------------------------------------------------
@app.route("/confirmation/<int:booking_id>")
def confirmation(booking_id):
    booking = store.get_booking(booking_id)
    if not booking:
        abort(404)
    event = store.get_event(booking["event_id"])
    tickets = [store.get_ticket(tid) for tid in booking["ticket_ids"]]
    payment = store.PAYMENTS.get(booking.get("payment_id"))
    return render_template(
        "confirmation.html",
        booking=booking,
        event=event,
        tickets=tickets,
        payment=payment,
        qr=_make_qr,
    )


@app.route("/my-tickets")
def my_tickets():
    bookings = store.list_user_bookings()
    rows = []
    for b in bookings:
        event = store.get_event(b["event_id"])
        rows.append(
            {
                "booking": b,
                "event": event,
                "tickets": [store.get_ticket(tid) for tid in b["ticket_ids"]],
            }
        )
    return render_template("my_tickets.html", rows=rows)


@app.route("/ticket/<int:ticket_id>")
def ticket_detail(ticket_id):
    ticket = store.get_ticket(ticket_id)
    if not ticket:
        abort(404)
    event = store.get_event(ticket["event_id"])
    booking = store.get_booking(ticket["booking_id"])
    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        event=event,
        booking=booking,
        qr=_make_qr,
    )


@app.route("/booking/<int:booking_id>/cancel", methods=["POST"])
def cancel_booking_route(booking_id):
    if store.cancel_booking(booking_id):
        flash("Booking cancelled and seats released.", "success")
    else:
        flash("We couldn't find that booking.", "error")
    return redirect(url_for("my_tickets"))


# ---------------------------------------------------------------------------
# Organizer dashboard (bonus, no auth)
# ---------------------------------------------------------------------------
@app.route("/organizer")
def organizer_dashboard():
    return render_template("organizer.html", report=store.organizer_report())


# ---------------------------------------------------------------------------
# QR helper
# ---------------------------------------------------------------------------
def _make_qr(payload: str) -> str:
    """Render a payload as an inline SVG <svg> string for templates."""
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(payload, image_factory=factory, box_size=12, border=2)
    buffer = io.BytesIO()
    img.save(buffer)
    return buffer.getvalue().decode("utf-8")


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------
@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, port=5001)
