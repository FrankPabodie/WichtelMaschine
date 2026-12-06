"""Seiten für Teilnehmer: Runde ansehen, beitreten, anmelden, Wichtel sehen."""

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from . import store, validation
from .easter import wishlist_reaction
from .security import get_throttle

bp = Blueprint("public", __name__)


def _round_or_404(slug):
    rnd = store.get_round_by_slug(slug)
    if rnd is None:
        abort(404)
    return rnd


def _current_participant(rnd):
    pid = session.get("rounds", {}).get(str(rnd["id"]))
    if not pid:
        return None
    return store.get_participant(pid, rnd["id"])


def _login(rnd, participant_id):
    rounds = dict(session.get("rounds", {}))
    rounds[str(rnd["id"])] = participant_id
    session["rounds"] = rounds
    session.permanent = True


def _logout(rnd):
    rounds = dict(session.get("rounds", {}))
    rounds.pop(str(rnd["id"]), None)
    session["rounds"] = rounds


def _render_round(rnd, status=200, join_name="", login_name=""):
    return (
        render_template(
            "round.html",
            r=rnd,
            participants=store.list_participants(rnd["id"]),
            join_name=join_name,
            login_name=login_name,
        ),
        status,
    )


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/r/<slug>")
def round_view(slug):
    rnd = _round_or_404(slug)
    if _current_participant(rnd):
        return redirect(url_for(".me", slug=slug))
    return _render_round(rnd)


@bp.post("/r/<slug>/beitreten")
def join(slug):
    rnd = _round_or_404(slug)
    name = store.clean_name(request.form.get("name", ""))
    pin = request.form.get("pin", "")
    pin_repeat = request.form.get("pin_repeat", "")

    if rnd["drawn_at"]:
        flash("Die Auslosung hat schon stattgefunden, die Anmeldung ist geschlossen.", "error")
        return _render_round(rnd, 409)

    error = validation.participant_name_error(name) or validation.pin_error(pin, pin_repeat)
    if error:
        flash(error, "error")
        return _render_round(rnd, 400, join_name=name)

    try:
        pid = store.add_participant(rnd["id"], name, pin)
    except store.NameTaken:
        flash(
            f"Den Namen „{name}“ gibt es in dieser Runde schon. Wenn du das bist, melde dich "
            "unten mit deiner PIN an – sonst wähle einen anderen Namen (z. B. mit Nachnamen).",
            "error",
        )
        return _render_round(rnd, 409, join_name=name, login_name=name)
    except store.RoundClosed:
        flash("Die Auslosung hat schon stattgefunden, die Anmeldung ist geschlossen.", "error")
        return _render_round(rnd, 409)

    _login(rnd, pid)
    flash(f"Willkommen in der Runde, {name}! Trag doch gleich deine Wünsche ein.", "success")
    return redirect(url_for(".me", slug=slug))


@bp.post("/r/<slug>/login")
def login(slug):
    rnd = _round_or_404(slug)
    name = store.clean_name(request.form.get("name", ""))
    pin = request.form.get("pin", "")

    throttle = get_throttle()
    key = f"p:{rnd['id']}:{store.name_key(name)}"
    locked = throttle.seconds_locked(key)
    if locked:
        minutes = (locked + 59) // 60
        flash(f"Zu viele Fehlversuche. Bitte warte etwa {minutes} Minute(n).", "error")
        return _render_round(rnd, 429, login_name=name)

    participant = None
    if len(name) <= validation.NAME_MAX and len(pin) <= validation.PIN_MAX:
        participant = store.check_login(rnd["id"], name, pin)
    if participant is None:
        throttle.failure(key)
        flash("Name oder PIN stimmt nicht. PIN vergessen? Frag den Organisator.", "error")
        return _render_round(rnd, 401, login_name=name)

    throttle.success(key)
    _login(rnd, participant["id"])
    return redirect(url_for(".me", slug=slug))


@bp.get("/r/<slug>/ich")
def me(slug):
    rnd = _round_or_404(slug)
    participant = _current_participant(rnd)
    if participant is None:
        return redirect(url_for(".round_view", slug=slug))
    recipient = None
    if rnd["drawn_at"] and participant["recipient_id"]:
        recipient = store.get_participant(participant["recipient_id"], rnd["id"])
    return render_template(
        "me.html",
        r=rnd,
        me=participant,
        recipient=recipient,
        participants=store.list_participants(rnd["id"]),
        wishlist_max=validation.WISHLIST_MAX,
    )


@bp.post("/r/<slug>/wunschzettel")
def wishlist(slug):
    rnd = _round_or_404(slug)
    participant = _current_participant(rnd)
    if participant is None:
        return redirect(url_for(".round_view", slug=slug))
    text = request.form.get("wishlist", "").strip()
    if len(text) > validation.WISHLIST_MAX:
        flash(f"Der Wunschzettel darf höchstens {validation.WISHLIST_MAX} Zeichen lang sein.", "error")
    else:
        store.set_wishlist(rnd["id"], participant["id"], text)
        reaction = wishlist_reaction(participant["wishlist"], text)
        if reaction:
            # Kategorie "egg:<emojis>" -> base.html lässt die Emojis regnen.
            flash(f"Gespeichert! {reaction.message}", f"egg:{reaction.rain}")
        else:
            flash("Wunschzettel gespeichert.", "success")
    return redirect(url_for(".me", slug=slug))


@bp.post("/r/<slug>/austreten")
def leave(slug):
    rnd = _round_or_404(slug)
    participant = _current_participant(rnd)
    if participant is None:
        return redirect(url_for(".round_view", slug=slug))
    try:
        store.remove_participant(rnd["id"], participant["id"])
    except store.RoundClosed:
        flash("Nach der Auslosung kannst du nicht mehr austreten. Sprich mit dem Organisator.", "error")
        return redirect(url_for(".me", slug=slug))
    _logout(rnd)
    flash("Du bist aus der Runde ausgetreten.", "info")
    return redirect(url_for(".round_view", slug=slug))


@bp.post("/r/<slug>/abmelden")
def logout(slug):
    rnd = _round_or_404(slug)
    _logout(rnd)
    flash("Du bist abgemeldet. Mit Name und PIN kommst du jederzeit wieder rein.", "info")
    return redirect(url_for(".round_view", slug=slug))
