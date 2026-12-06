"""Eingabeprüfung für Formulare. Jede Funktion gibt eine Fehlermeldung oder None zurück."""

from datetime import date

from .store import clean_name

NAME_MAX = 40
PIN_MIN = 4
PIN_MAX = 64
ADMIN_PASSWORD_MAX = 200
WISHLIST_MAX = 2000
ROUND_NAME_MAX = 80
BUDGET_MAX = 40
DESCRIPTION_MAX = 1000


def participant_name_error(name):
    name = clean_name(name)
    if not name:
        return "Bitte gib deinen Namen ein."
    if len(name) > NAME_MAX:
        return f"Der Name darf höchstens {NAME_MAX} Zeichen lang sein."
    return None


def pin_error(pin, pin_repeat=None):
    if len(pin) < PIN_MIN:
        return f"Die PIN muss mindestens {PIN_MIN} Zeichen lang sein."
    if len(pin) > PIN_MAX:
        return f"Die PIN darf höchstens {PIN_MAX} Zeichen lang sein."
    if pin_repeat is not None and pin != pin_repeat:
        return "Die beiden PINs stimmen nicht überein."
    return None


def round_form(form):
    """Liest und prüft das Runden-Formular. Gibt (daten, fehler) zurück."""
    data = {
        "name": clean_name(form.get("name", "")),
        "budget": clean_name(form.get("budget", "")),
        "event_date": form.get("event_date", "").strip(),
        "description": form.get("description", "").strip(),
    }
    if not data["name"]:
        return data, "Bitte gib der Runde einen Namen."
    if len(data["name"]) > ROUND_NAME_MAX:
        return data, f"Der Name der Runde darf höchstens {ROUND_NAME_MAX} Zeichen lang sein."
    if len(data["budget"]) > BUDGET_MAX:
        return data, f"Das Budget darf höchstens {BUDGET_MAX} Zeichen lang sein."
    if len(data["description"]) > DESCRIPTION_MAX:
        return data, f"Die Beschreibung darf höchstens {DESCRIPTION_MAX} Zeichen lang sein."
    if data["event_date"]:
        try:
            date.fromisoformat(data["event_date"])
        except ValueError:
            return data, "Das Datum ist ungültig."
    return data, None
