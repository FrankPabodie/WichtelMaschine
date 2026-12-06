"""Verwaltung: Ersteinrichtung und Admin-Passwort ändern.

    python manage.py init       # legt instance/config.json an (fragt nach Admin-Passwort)
    python manage.py passwort   # ändert das Admin-Passwort
"""

import argparse
import getpass
import json
import secrets
import sys
from pathlib import Path

from werkzeug.security import generate_password_hash

ROOT = Path(__file__).resolve().parent
INSTANCE = ROOT / "instance"
CONFIG = INSTANCE / "config.json"
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 200  # wie validation.ADMIN_PASSWORD_MAX


def ask_password():
    while True:
        password = getpass.getpass(f"Admin-Passwort festlegen (mind. {MIN_PASSWORD_LENGTH} Zeichen, Eingabe unsichtbar): ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"Das Passwort ist zu kurz (mindestens {MIN_PASSWORD_LENGTH} Zeichen).")
            continue
        if len(password) > MAX_PASSWORD_LENGTH:
            print(f"Das Passwort ist zu lang (höchstens {MAX_PASSWORD_LENGTH} Zeichen).")
            continue
        if password != getpass.getpass("Passwort wiederholen: "):
            print("Die Passwörter stimmen nicht überein. Nochmal bitte.")
            continue
        return password


def load_config():
    with open(CONFIG, encoding="utf-8") as fh:
        return json.load(fh)


def save_config(cfg):
    INSTANCE.mkdir(exist_ok=True)
    tmp = CONFIG.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)
    tmp.replace(CONFIG)


def cmd_init(_args):
    if CONFIG.exists():
        return 0
    print("Willkommen bei der Wichtel-Maschine! Einmalige Einrichtung:\n")
    cfg = {
        "secret_key": secrets.token_hex(32),
        "admin_password_hash": generate_password_hash(ask_password()),
        "port": 8080,
    }
    save_config(cfg)
    print(f"\nGespeichert in {CONFIG}. Diese Datei NICHT weitergeben (sie ist in .gitignore).\n")
    return 0


def cmd_password(_args):
    if not CONFIG.exists():
        print("Noch nicht eingerichtet – starte erst 'python manage.py init'.")
        return 1
    cfg = load_config()
    cfg["admin_password_hash"] = generate_password_hash(ask_password())
    save_config(cfg)
    print("Admin-Passwort geändert. Starte den Server neu, damit es gilt.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Wichtel-Maschine verwalten")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="Ersteinrichtung (nur wenn noch keine Konfiguration existiert)").set_defaults(func=cmd_init)
    sub.add_parser("passwort", help="Admin-Passwort ändern").set_defaults(func=cmd_password)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (KeyboardInterrupt, EOFError):
        print("\nAbgebrochen.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
