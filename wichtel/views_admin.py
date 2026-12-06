"""Admin-Bereich: Runden anlegen, verwalten, auslosen."""

from functools import wraps

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from . import store, validation
from .draw import MIN_PARTICIPANTS
from .security import get_throttle

bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for(".login", next=request.path))
        return view(*args, **kwargs)

    return wrapper


def _round_or_404(round_id):
    rnd = store.get_round(round_id)
    if rnd is None:
        abort(404)
    return rnd


def _safe_next(target):
    # Nur interne Admin-Pfade zulassen (kein Open-Redirect).
    if target and target.startswith("/admin") and not target.startswith("//"):
        return target
    return url_for(".dashboard")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin"):
        return redirect(url_for(".dashboard"))
    next_url = request.values.get("next", "")
    if request.method == "POST":
        throttle = get_throttle()
        key = f"admin:{request.remote_addr}"
        locked = throttle.seconds_locked(key)
        if locked:
            flash(f"Zu viele Fehlversuche. Bitte warte etwa {(locked + 59) // 60} Minute(n).", "error")
            return render_template("admin_login.html", next=next_url), 429
        password = request.form.get("password", "")
        if len(password) <= validation.ADMIN_PASSWORD_MAX and check_password_hash(
            current_app.config["ADMIN_PASSWORD_HASH"], password
        ):
            throttle.success(key)
            session["admin"] = True
            session.permanent = True
            return redirect(_safe_next(next_url))
        throttle.failure(key)
        flash("Falsches Passwort.", "error")
        return render_template("admin_login.html", next=next_url), 401
    return render_template("admin_login.html", next=next_url)


@bp.post("/logout")
def logout():
    session.pop("admin", None)
    flash("Admin-Bereich verlassen.", "info")
    return redirect(url_for("public.index"))


@bp.get("/")
@admin_required
def dashboard():
    return render_template("admin_dashboard.html", rounds=store.list_rounds(), form={})


@bp.post("/runden")
@admin_required
def create_round():
    data, error = validation.round_form(request.form)
    if error:
        flash(error, "error")
        return render_template("admin_dashboard.html", rounds=store.list_rounds(), form=data), 400
    round_id = store.create_round(**data)
    flash("Runde erstellt! Schick jetzt den Einladungslink an deine Freunde.", "success")
    return redirect(url_for(".round_detail", round_id=round_id))


@bp.get("/runde/<int:round_id>")
@admin_required
def round_detail(round_id):
    rnd = _round_or_404(round_id)
    return render_template(
        "admin_round.html",
        r=rnd,
        participants=store.list_participants(round_id),
        min_participants=MIN_PARTICIPANTS,
    )


@bp.post("/runde/<int:round_id>/bearbeiten")
@admin_required
def edit_round(round_id):
    _round_or_404(round_id)
    data, error = validation.round_form(request.form)
    if error:
        flash(error, "error")
    else:
        store.update_round(round_id, **data)
        flash("Runde gespeichert.", "success")
    return redirect(url_for(".round_detail", round_id=round_id))


@bp.post("/runde/<int:round_id>/auslosen")
@admin_required
def draw(round_id):
    _round_or_404(round_id)
    try:
        store.draw(round_id)
    except store.TooFewParticipants:
        flash(f"Für die Auslosung braucht es mindestens {MIN_PARTICIPANTS} Teilnehmer.", "error")
    except store.RoundClosed:
        flash("Diese Runde wurde bereits ausgelost.", "error")
    else:
        flash("Ausgelost! Jeder sieht seinen Wichtel jetzt nach dem Anmelden.", "success")
    return redirect(url_for(".round_detail", round_id=round_id))


@bp.post("/runde/<int:round_id>/zuruecksetzen")
@admin_required
def reset_draw(round_id):
    _round_or_404(round_id)
    store.reset_draw(round_id)
    flash("Auslosung zurückgesetzt. Die Anmeldung ist wieder offen.", "info")
    return redirect(url_for(".round_detail", round_id=round_id))


@bp.post("/runde/<int:round_id>/loeschen")
@admin_required
def delete_round(round_id):
    rnd = _round_or_404(round_id)
    store.delete_round(round_id)
    flash(f"Runde „{rnd['name']}“ gelöscht.", "info")
    return redirect(url_for(".dashboard"))


@bp.post("/runde/<int:round_id>/teilnehmer/<int:participant_id>/entfernen")
@admin_required
def remove_participant(round_id, participant_id):
    _round_or_404(round_id)
    participant = store.get_participant(participant_id, round_id)
    if participant is None:
        abort(404)
    try:
        store.remove_participant(round_id, participant_id)
    except store.RoundClosed:
        flash("Nach der Auslosung kann niemand entfernt werden. Setze die Auslosung erst zurück.", "error")
    else:
        flash(f"{participant['name']} wurde entfernt.", "info")
    return redirect(url_for(".round_detail", round_id=round_id))


@bp.post("/runde/<int:round_id>/teilnehmer/<int:participant_id>/pin")
@admin_required
def reset_pin(round_id, participant_id):
    _round_or_404(round_id)
    participant = store.get_participant(participant_id, round_id)
    if participant is None:
        abort(404)
    pin = request.form.get("pin", "")
    error = validation.pin_error(pin)
    if error:
        flash(error, "error")
    else:
        store.set_pin(round_id, participant_id, pin)
        flash(f"Neue PIN für {participant['name']} gesetzt. Gib die PIN am besten persönlich weiter.", "success")
    return redirect(url_for(".round_detail", round_id=round_id))


@bp.route("/runde/<int:round_id>/ergebnis", methods=["GET", "POST"])
@admin_required
def results(round_id):
    rnd = _round_or_404(round_id)
    if not rnd["drawn_at"]:
        flash("Diese Runde wurde noch nicht ausgelost.", "error")
        return redirect(url_for(".round_detail", round_id=round_id))
    if request.method == "GET":
        return render_template("admin_results_confirm.html", r=rnd)
    return render_template("admin_results.html", r=rnd, results=store.results(round_id))
