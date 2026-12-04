import pytest
from werkzeug.security import generate_password_hash

from wichtel import create_app

ADMIN_PASSWORD = "geheim-genug"
CSRF = "test-csrf-token"


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "ADMIN_PASSWORD_HASH": generate_password_hash(ADMIN_PASSWORD),
            "DATABASE": str(tmp_path / "test.db"),
            "PUBLIC_URL_FILE": str(tmp_path / "public_url.txt"),
            "MUSIC_DIR": str(tmp_path / "music"),
        }
    )


class Client:
    """Kleiner Wrapper um den Flask-Testclient, der das CSRF-Token mitschickt."""

    def __init__(self, app):
        self.c = app.test_client()
        with self.c.session_transaction() as sess:
            sess["_csrf"] = CSRF

    def get(self, url, **kw):
        return self.c.get(url, **kw)

    def post(self, url, data=None, csrf=True, **kw):
        data = dict(data or {})
        if csrf:
            data["_csrf"] = CSRF
        return self.c.post(url, data=data, **kw)


@pytest.fixture
def make_client(app):
    return lambda: Client(app)


@pytest.fixture
def admin(make_client):
    client = make_client()
    resp = client.post("/admin/login", {"password": ADMIN_PASSWORD})
    assert resp.status_code == 302
    return client
