"""Wichtel-Maschine: kleine Flask-App zum Wichteln mit Freunden."""

import json
import os
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, current_app, render_template, request, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

from . import db
from .easter import not_found_excuse
from .security import init_security

CONFIG_FILENAME = "config.json"
PUBLIC_URL_FILENAME = "public_url.txt"
MUSIC_EXTENSIONS = {".mp3", ".ogg", ".oga", ".m4a", ".aac", ".opus", ".wav", ".webm", ".flac"}


def load_instance_config(instance_path):
    """Liest instance/config.json (Secret-Key, Admin-Passwort-Hash, Port)."""
    path = Path(instance_path) / CONFIG_FILENAME
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    app.config.update(
        DATABASE=os.path.join(app.instance_path, "wichtel.db"),
        # Feste URL (z. B. in Tests); sonst liest die App die Tunnel-URL aus PUBLIC_URL_FILE,
        # die run.py schreibt. So überlebt der Link einen Neustart des Webservers.
        PUBLIC_URL=None,
        PUBLIC_URL_FILE=os.path.join(app.instance_path, PUBLIC_URL_FILENAME),
        MUSIC_DIR=os.path.join(app.root_path, "static", "music"),
        # Geänderte HTML-Vorlagen gelten sofort, ohne Neustart.
        TEMPLATES_AUTO_RELOAD=True,
        PERMANENT_SESSION_LIFETIME=timedelta(days=90),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=64 * 1024,
    )

    if test_config is None:
        cfg = load_instance_config(app.instance_path)
        if cfg is None:
            raise RuntimeError(
                "Keine Konfiguration gefunden. Bitte zuerst 'python manage.py init' ausführen."
            )
        app.config["SECRET_KEY"] = cfg["secret_key"]
        app.config["ADMIN_PASSWORD_HASH"] = cfg["admin_password_hash"]
    else:
        app.config.update(test_config)

    # cloudflared leitet Anfragen lokal weiter und setzt X-Forwarded-* Header.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)
    init_security(app)

    from .views_admin import bp as admin_bp
    from .views_public import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    @app.template_filter("datum")
    def format_date(value):
        if not value:
            return ""
        try:
            return date.fromisoformat(value).strftime("%d.%m.%Y")
        except ValueError:
            return value

    @app.context_processor
    def inject_helpers():
        return {
            "external_url": external_url,
            "link_is_local_only": link_is_local_only,
            "countdown": countdown,
            "music_tracks": music_tracks,
            "static_url": static_url,
        }

    @app.errorhandler(400)
    def bad_request(err):
        return render_template("error.html", code=400, message=err.description), 400

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error_404.html", excuse=not_found_excuse()), 404

    return app


def public_base_url():
    """Basis-URL für Links, die verschickt werden (Tunnel-URL, falls aktiv)."""
    public = current_app.config.get("PUBLIC_URL") or _read_public_url_file()
    if public:
        return public.rstrip("/")
    return request.host_url.rstrip("/")


def _read_public_url_file():
    path = current_app.config.get("PUBLIC_URL_FILE")
    if not path:
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read().strip() or None
    except OSError:
        return None


def external_url(endpoint, **values):
    return public_base_url() + url_for(endpoint, **values)


def link_is_local_only():
    if current_app.config.get("PUBLIC_URL") or _read_public_url_file():
        return False
    host = request.host.split(":")[0]
    return host in ("127.0.0.1", "localhost", "::1", "[::1]")


def countdown(event_date, today=None):
    """Text für den Bescherungs-Countdown, oder None ohne (gültiges) Datum."""
    if not event_date:
        return None
    try:
        target = date.fromisoformat(event_date)
    except ValueError:
        return None
    days = (target - (today or date.today())).days
    if days > 1:
        return {"kind": "future", "days": days, "text": f"Noch {days} Tage bis zur Bescherung"}
    if days == 1:
        return {"kind": "tomorrow", "days": 1, "text": "Morgen ist Bescherung! 🎄"}
    if days == 0:
        return {"kind": "today", "days": 0, "text": "Heute ist Bescherung! 🎉"}
    return {"kind": "past", "days": days, "text": "Die Bescherung ist vorbei – hoffentlich war's schön! 🎁"}


def music_tracks():
    """URLs aller Musikdateien in static/music (leer, wenn keine da sind)."""
    music_dir = current_app.config.get("MUSIC_DIR")
    try:
        names = sorted(os.listdir(music_dir))
    except OSError:
        return []
    return [
        url_for("static", filename=f"music/{name}")
        for name in names
        if os.path.splitext(name)[1].lower() in MUSIC_EXTENSIONS
    ]


def static_url(filename):
    """url_for('static') mit Änderungszeit als Cache-Breaker, damit neue CSS/JS sofort greifen."""
    try:
        version = int(os.path.getmtime(os.path.join(current_app.static_folder, filename)))
    except OSError:
        version = 0
    return url_for("static", filename=filename, v=version)
