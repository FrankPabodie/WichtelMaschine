"""Seiten für Teilnehmer: Runde ansehen, beitreten, anmelden, Wichtel sehen."""

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from . import store, validation
from .easter import wishlist_reaction
from .security import get_throttle, participant_throttle_key

bp = Blueprint("public", __name__)


def _round_or_404(slug):
    rnd = store.get_round_by_slug(slug)
    if rnd is None:
        abort(404)
    return rnd


def _current_participant(rnd):
    """Der angemeldete Teilnehmer – aber nur, wenn seine PIN seit dem Login nicht geändert wurde."""
    entry = session.get("rounds", {}).get(str(rnd["id"]))
    if not entry:
        return None
    # Ältere Sitzungen speichern nur die ID (= Version 0).
    pid, version = (entry, 0) if isinstance(entry, int) else entry
    participant = store.get_participant(pid, rnd["id"])
    if participant is None or participant["pin_version"] != version:
        return None
    return participant


def _login(rnd, participant):
    rounds = dict(session.get("rounds", {}))
    rounds[str(rnd["id"])] = [participant["id"], participant["pin_version"]]
    session["rounds"] = rounds
    session.permanent = True


def _participant_or_redirect(rnd):
    """(Teilnehmer, None) oder (None, Redirect) – auch solange die Einmal-PIN ersetzt werden muss."""
    participant = _current_participant(rnd)
    if participant is None:
        return None, redirect(url_for(".round_view", slug=rnd["slug"]))
    if participant["pin_must_change"]:
        return None, redirect(url_for(".me", slug=rnd["slug"]))
    return participant, None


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

    _login(rnd, store.get_participant(pid, rnd["id"]))
    flash(f"Willkommen in der Runde, {name}! Trag doch gleich deine Wünsche ein.", "success")
    return redirect(url_for(".me", slug=slug))


@bp.post("/r/<slug>/login")
def login(slug):
    rnd = _round_or_404(slug)
    name = store.clean_name(request.form.get("name", ""))
    pin = request.form.get("pin", "")

    throttle = get_throttle()
    key = participant_throttle_key(rnd["id"], store.name_key(name))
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
    _login(rnd, participant)
    if participant["pin_must_change"]:
        flash("Das war deine Einmal-PIN vom Organisator. Wähle jetzt deine eigene PIN.", "info")
    return redirect(url_for(".me", slug=slug))


@bp.get("/r/<slug>/ich")
def me(slug):
    rnd = _round_or_404(slug)
    participant = _current_participant(rnd)
    if participant is None:
        return redirect(url_for(".round_view", slug=slug))
    if participant["pin_must_change"]:
        return render_template("new_pin.html", r=rnd, me=participant)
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


@bp.post("/r/<slug>/neue-pin")
def new_pin(slug):
    rnd = _round_or_404(slug)
    participant = _current_participant(rnd)
    if participant is None:
        return redirect(url_for(".round_view", slug=slug))
    pin = request.form.get("pin", "")
    error = validation.pin_error(pin, request.form.get("pin_repeat", ""))
    if not error and store.pin_matches(participant, pin):
        error = "Bitte wähle eine eigene PIN – nicht die Einmal-PIN vom Organisator."
    if error:
        flash(error, "error")
        return render_template("new_pin.html", r=rnd, me=participant), 400
    store.set_pin(rnd["id"], participant["id"], pin)
    # Neue Version -> andere Geräte sind abgemeldet, dieses bleibt angemeldet.
    _login(rnd, store.get_participant(participant["id"], rnd["id"]))
    flash("Deine neue PIN ist gespeichert. Nur du kennst sie. 🔒", "success")
    return redirect(url_for(".me", slug=slug))


@bp.post("/r/<slug>/wunschzettel")
def wishlist(slug):
    rnd = _round_or_404(slug)
    participant, redirect_response = _participant_or_redirect(rnd)
    if redirect_response:
        return redirect_response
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
    participant, redirect_response = _participant_or_redirect(rnd)
    if redirect_response:
        return redirect_response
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
