"""CSRF-Schutz, Login-Bremse und Sicherheits-Header."""

import hmac
import secrets
import threading
import time

from flask import abort, request, session


def csrf_token():
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token


class LoginThrottle:
    """Sperrt einen Schlüssel (z. B. Name in einer Runde) nach zu vielen Fehlversuchen."""

    def __init__(self, max_failures=5, window_seconds=15 * 60, lock_seconds=10 * 60):
        self.max_failures = max_failures
        self.window = window_seconds
        self.lock_seconds = lock_seconds
        self._lock = threading.Lock()
        self._entries = {}  # key -> [failures, first_failure_ts, locked_until_ts]

    def seconds_locked(self, key):
        with self._lock:
            entry = self._entries.get(key)
            if not entry:
                return 0
            remaining = entry[2] - time.monotonic()
            return int(remaining) + 1 if remaining > 0 else 0

    def failure(self, key):
        now = time.monotonic()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None or now - entry[1] > self.window:
                entry = [0, now, 0.0]
                self._entries[key] = entry
            entry[0] += 1
            if entry[0] >= self.max_failures:
                entry[2] = now + self.lock_seconds
                entry[0] = 0
                entry[1] = now

    def success(self, key):
        with self._lock:
            self._entries.pop(key, None)


def participant_throttle_key(round_id, name_key):
    return f"p:{round_id}:{name_key}"


def get_throttle():
    from flask import current_app

    return current_app.extensions["login_throttle"]


def init_security(app):
    app.extensions["login_throttle"] = LoginThrottle()
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def csrf_protect():
        if request.method != "POST":
            return
        sent = request.form.get("_csrf", "")
        expected = session.get("_csrf")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, "Das Formular ist abgelaufen. Bitte lade die Seite neu und versuche es nochmal.")

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.path.startswith("/static/"):
            # Darf gecacht werden, wird aber jedes Mal kurz nachgefragt -> Änderungen greifen sofort.
            response.headers["Cache-Control"] = "no-cache"
        else:
            # Persönliche Seiten (wer wen beschenkt) sollen nirgends gecacht werden.
            response.headers["Cache-Control"] = "no-store"
        return response
