"""Längenlimits werden auch serverseitig geprüft, und Eingaben landen nie als Code im HTML/SQL."""

from tests.test_app import create_round, join

XSS = '<script>alert(1)</script>"><img src=x onerror=alert(2)>'
SQL = "Robert'); DROP TABLE participants;--"


def test_length_limits_enforced_by_server(admin, make_client):
    """maxlength im Browser lässt sich umgehen – der Server muss trotzdem ablehnen."""
    slug, round_id = create_round(admin)

    assert join(make_client(), slug, "A" * 41).status_code == 400
    assert join(make_client(), slug, "Anna", pin="1" * 65).status_code == 400

    c = make_client()
    assert join(c, slug, "Anna").status_code == 302
    c.post(f"/r/{slug}/wunschzettel", {"wishlist": "x" * 2001})
    assert "x" * 2001 not in c.get(f"/r/{slug}/ich").get_data(as_text=True)
    c.post(f"/r/{slug}/wunschzettel", {"wishlist": "x" * 2000})
    assert "x" * 2000 in c.get(f"/r/{slug}/ich").get_data(as_text=True)

    for field, size in [("name", 81), ("budget", 41), ("description", 1001)]:
        data = {"name": "Runde", "budget": "", "event_date": "", "description": ""}
        data[field] = "y" * size
        admin.post(f"/admin/runde/{round_id}/bearbeiten", data)
        detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
        assert "höchstens" in detail and "y" * size not in detail, field
    assert admin.post("/admin/runden", {"name": "R", "event_date": "kein-datum"}).status_code == 400

    # Riesige Anfragen werden komplett abgelehnt (Limit 64 KB).
    assert c.post(f"/r/{slug}/wunschzettel", {"wishlist": "z" * 70_000}).status_code == 413


def test_overlong_login_inputs_are_just_wrong(admin, make_client):
    slug, _ = create_round(admin)
    join(make_client(), slug, "Anna")
    resp = make_client().post(f"/r/{slug}/login", {"name": "Anna", "pin": "1" * 5000})
    assert resp.status_code == 401
    assert make_client().post("/admin/login", {"password": "p" * 5000}).status_code == 401


def test_script_in_every_field_is_escaped(admin, make_client):
    slug, round_id = create_round(admin)
    admin.post(
        f"/admin/runde/{round_id}/bearbeiten",
        {"name": "Runde " + XSS[:60], "budget": XSS[:40], "event_date": "", "description": XSS},
    )
    clients = []
    for i, name in enumerate([XSS[:40], "Ben", "Clara"]):
        c = make_client()
        assert join(c, slug, name).status_code == 302
        c.post(f"/r/{slug}/wunschzettel", {"wishlist": XSS})
        clients.append(c)
    admin.post(f"/admin/runde/{round_id}/auslosen")

    pages = [c.get(f"/r/{slug}/ich").get_data(as_text=True) for c in clients]
    pages += [
        make_client().get(f"/r/{slug}").get_data(as_text=True),
        admin.get("/admin/").get_data(as_text=True),
        admin.get(f"/admin/runde/{round_id}").get_data(as_text=True),
        admin.post(f"/admin/runde/{round_id}/ergebnis").get_data(as_text=True),
    ]
    for page in pages:
        assert "<script>alert" not in page
        assert "<img src=x" not in page
        assert "&lt;script&gt;" in page or "&lt;img" in page or "&lt;scr" in page


def test_sql_in_inputs_is_stored_as_text(admin, make_client):
    slug, round_id = create_round(admin)
    c = make_client()
    assert join(c, slug, SQL).status_code == 302
    c.post(f"/r/{slug}/wunschzettel", {"wishlist": SQL})
    page = c.get(f"/r/{slug}/ich").get_data(as_text=True)
    assert "Robert&#39;); DROP TABLE participants;--" in page
    # Tabelle existiert noch, weitere Anmeldungen funktionieren.
    assert join(make_client(), slug, "Ben").status_code == 302
    assert "<td>Ben</td>" in admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
