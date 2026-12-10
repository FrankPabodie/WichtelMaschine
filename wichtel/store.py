"""Datenzugriff für Runden und Teilnehmer."""

import secrets
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, now_iso, transaction
from .draw import MIN_PARTICIPANTS, make_assignment


class StoreError(Exception):
    pass


class RoundClosed(StoreError):
    pass


class NameTaken(StoreError):
    pass


class TooFewParticipants(StoreError):
    pass


def clean_name(name):
    return " ".join((name or "").split())


def name_key(name):
    return clean_name(name).casefold()


# --- Runden -----------------------------------------------------------------


def list_rounds():
    return get_db().execute(
        """
        SELECT r.*, COUNT(p.id) AS participant_count
        FROM rounds r LEFT JOIN participants p ON p.round_id = r.id
        GROUP BY r.id
        ORDER BY r.created_at DESC, r.id DESC
        """
    ).fetchall()


def get_round(round_id):
    return get_db().execute("SELECT * FROM rounds WHERE id = ?", (round_id,)).fetchone()


def get_round_by_slug(slug):
    return get_db().execute("SELECT * FROM rounds WHERE slug = ?", (slug,)).fetchone()


def create_round(name, budget, event_date, description):
    with transaction() as conn:
        while True:
            slug = secrets.token_urlsafe(8)
            if not conn.execute("SELECT 1 FROM rounds WHERE slug = ?", (slug,)).fetchone():
                break
        cur = conn.execute(
            """INSERT INTO rounds (slug, name, budget, event_date, description, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (slug, name, budget, event_date, description, now_iso()),
        )
        return cur.lastrowid


def update_round(round_id, name, budget, event_date, description):
    with transaction() as conn:
        conn.execute(
            "UPDATE rounds SET name = ?, budget = ?, event_date = ?, description = ? WHERE id = ?",
            (name, budget, event_date, description, round_id),
        )


def delete_round(round_id):
    with transaction() as conn:
        conn.execute("UPDATE participants SET recipient_id = NULL WHERE round_id = ?", (round_id,))
        conn.execute("DELETE FROM participants WHERE round_id = ?", (round_id,))
        conn.execute("DELETE FROM rounds WHERE id = ?", (round_id,))


# --- Teilnehmer -------------------------------------------------------------


def list_participants(round_id):
    return get_db().execute(
        "SELECT * FROM participants WHERE round_id = ? ORDER BY name_key", (round_id,)
    ).fetchall()


def get_participant(participant_id, round_id):
    return get_db().execute(
        "SELECT * FROM participants WHERE id = ? AND round_id = ?", (participant_id, round_id)
    ).fetchone()


def check_login(round_id, name, pin):
    """Gibt den Teilnehmer zurück, wenn Name und PIN stimmen, sonst None."""
    row = get_db().execute(
        "SELECT * FROM participants WHERE round_id = ? AND name_key = ?",
        (round_id, name_key(name)),
    ).fetchone()
    if row is None or not check_password_hash(row["pin_hash"], pin):
        return None
    return row


def add_participant(round_id, name, pin):
    name = clean_name(name)
    try:
        with transaction() as conn:
            rnd = conn.execute("SELECT drawn_at FROM rounds WHERE id = ?", (round_id,)).fetchone()
            if rnd is None or rnd["drawn_at"]:
                raise RoundClosed()
            cur = conn.execute(
                """INSERT INTO participants (round_id, name, name_key, pin_hash, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (round_id, name, name_key(name), generate_password_hash(pin), now_iso()),
            )
            return cur.lastrowid
    except sqlite3.IntegrityError as exc:
        raise NameTaken() from exc


def remove_participant(round_id, participant_id):
    with transaction() as conn:
        rnd = conn.execute("SELECT drawn_at FROM rounds WHERE id = ?", (round_id,)).fetchone()
        if rnd is None or rnd["drawn_at"]:
            raise RoundClosed()
        conn.execute(
            "DELETE FROM participants WHERE id = ? AND round_id = ?", (participant_id, round_id)
        )


def set_pin(round_id, participant_id, pin, must_change=False):
    """Setzt eine neue PIN und meldet alle Geräte ab. Gibt die neue pin_version zurück.

    must_change=True: Einmal-PIN vom Organisator, die beim nächsten Login ersetzt werden muss.
    """
    with transaction() as conn:
        conn.execute(
            """UPDATE participants
               SET pin_hash = ?, pin_must_change = ?, pin_version = pin_version + 1
               WHERE id = ? AND round_id = ?""",
            (generate_password_hash(pin), 1 if must_change else 0, participant_id, round_id),
        )
        row = conn.execute(
            "SELECT pin_version FROM participants WHERE id = ? AND round_id = ?",
            (participant_id, round_id),
        ).fetchone()
    return row["pin_version"] if row else None


def reset_pin(round_id, participant_id):
    """Erzeugt eine zufällige 6-stellige Einmal-PIN, die der Teilnehmer ersetzen muss."""
    one_time_pin = f"{secrets.randbelow(10**6):06d}"
    set_pin(round_id, participant_id, one_time_pin, must_change=True)
    return one_time_pin


def pin_matches(participant, pin):
    return check_password_hash(participant["pin_hash"], pin)


def set_wishlist(round_id, participant_id, wishlist):
    with transaction() as conn:
        conn.execute(
            "UPDATE participants SET wishlist = ? WHERE id = ? AND round_id = ?",
            (wishlist, participant_id, round_id),
        )


# --- Auslosung --------------------------------------------------------------


def draw(round_id):
    with transaction() as conn:
        rnd = conn.execute("SELECT drawn_at FROM rounds WHERE id = ?", (round_id,)).fetchone()
        if rnd is None or rnd["drawn_at"]:
            raise RoundClosed()
        ids = [
            row["id"]
            for row in conn.execute("SELECT id FROM participants WHERE round_id = ?", (round_id,))
        ]
        if len(ids) < MIN_PARTICIPANTS:
            raise TooFewParticipants()
        for giver, receiver in make_assignment(ids).items():
            conn.execute("UPDATE participants SET recipient_id = ? WHERE id = ?", (receiver, giver))
        conn.execute("UPDATE rounds SET drawn_at = ? WHERE id = ?", (now_iso(), round_id))


def reset_draw(round_id):
    with transaction() as conn:
        conn.execute("UPDATE participants SET recipient_id = NULL WHERE round_id = ?", (round_id,))
        conn.execute("UPDATE rounds SET drawn_at = NULL WHERE id = ?", (round_id,))


def results(round_id):
    return get_db().execute(
        """
        SELECT giver.name AS giver, receiver.name AS receiver
        FROM participants giver
        LEFT JOIN participants receiver ON receiver.id = giver.recipient_id
        WHERE giver.round_id = ?
        ORDER BY giver.name_key
        """,
        (round_id,),
    ).fetchall()
