import re

from tests.conftest import ADMIN_PASSWORD


def create_round(admin, name="Freunde 2026"):
    resp = admin.post(
        "/admin/runden",
        {"name": name, "budget": "20 €", "event_date": "2026-12-20", "description": "Treffen um 19 Uhr"},
    )
    assert resp.status_code == 302
    detail = admin.get(resp.headers["Location"]).get_data(as_text=True)
    slug = re.search(r"/r/([A-Za-z0-9_-]+)", detail).group(1)
    round_id = int(re.search(r"/admin/runde/(\d+)", resp.headers["Location"]).group(1))
    return slug, round_id


def join(client, slug, name, pin="1234"):
    return client.post(f"/r/{slug}/beitreten", {"name": name, "pin": pin, "pin_repeat": pin})


def test_admin_requires_login(make_client):
    client = make_client()
    resp = client.get("/admin/")
    assert resp.status_code == 302
    assert "/admin/login" in resp.headers["Location"]


def test_admin_wrong_password(make_client):
    client = make_client()
    resp = client.post("/admin/login", {"password": "falsch"})
    assert resp.status_code == 401


def test_admin_login_throttled(make_client):
    client = make_client()
    for _ in range(5):
        client.post("/admin/login", {"password": "falsch"})
    resp = client.post("/admin/login", {"password": ADMIN_PASSWORD})
    assert resp.status_code == 429


def test_csrf_required(admin):
    resp = admin.post("/admin/runden", {"name": "X"}, csrf=False)
    assert resp.status_code == 400


def test_full_flow(admin, make_client):
    slug, round_id = create_round(admin)

    page = make_client().get(f"/r/{slug}").get_data(as_text=True)
    assert "Freunde 2026" in page and "20 €" in page and "20.12.2026" in page

    names = ["Anna", "Ben", "Clara", "Dave"]
    clients = {}
    for name in names:
        c = make_client()
        resp = join(c, slug, name)
        assert resp.status_code == 302, name
        clients[name] = c

    clients["Anna"].post(f"/r/{slug}/wunschzettel", {"wishlist": "Ein gutes Buch"})

    # Vor der Auslosung: kein Wichtelkind sichtbar
    assert "Warten auf die Auslosung" in clients["Ben"].get(f"/r/{slug}/ich").get_data(as_text=True)
    # Ergebnisse gibt es noch nicht
    assert admin.get(f"/admin/runde/{round_id}/ergebnis").status_code == 302

    resp = admin.post(f"/admin/runde/{round_id}/auslosen")
    assert resp.status_code == 302

    # Nach der Auslosung kann niemand mehr beitreten
    assert join(make_client(), slug, "Eve").status_code == 409

    assignments = {}
    for name, c in clients.items():
        html = c.get(f"/r/{slug}/ich").get_data(as_text=True)
        match = re.search(r'class="recipient-name">([^<]+)<', html)
        assert match, name
        assignments[name] = match.group(1)
        if match.group(1) == "Anna":
            assert "Ein gutes Buch" in html

    assert sorted(assignments.values()) == sorted(names)
    assert all(giver != receiver for giver, receiver in assignments.items())

    # Admin-Übersicht verrät die Zuteilung nicht ...
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    assert "recipient" not in detail and "→" not in detail
    # ... erst nach bewusster Bestätigung
    assert "Ergebnisse aufdecken?" in admin.get(f"/admin/runde/{round_id}/ergebnis").get_data(as_text=True)
    results = admin.post(f"/admin/runde/{round_id}/ergebnis").get_data(as_text=True)
    for giver, receiver in assignments.items():
        assert re.search(rf"<td>{giver}</td>\s*<td[^>]*>[^<]*</td>\s*<td>{receiver}</td>", results)

    # Teilnehmer können die Ergebnisse nicht abrufen
    assert clients["Anna"].post(f"/admin/runde/{round_id}/ergebnis").status_code == 302

    # Zurücksetzen öffnet die Anmeldung wieder
    admin.post(f"/admin/runde/{round_id}/zuruecksetzen")
    assert join(make_client(), slug, "Eve").status_code == 302


def test_too_few_participants(admin, make_client):
    slug, round_id = create_round(admin)
    join(make_client(), slug, "Anna")
    join(make_client(), slug, "Ben")
    admin.post(f"/admin/runde/{round_id}/auslosen")
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    assert "Anmeldung offen" in detail


def test_duplicate_name_case_insensitive(admin, make_client):
    slug, _ = create_round(admin)
    assert join(make_client(), slug, "Anna").status_code == 302
    assert join(make_client(), slug, "  anna ").status_code == 409


def test_pin_validation(admin, make_client):
    slug, _ = create_round(admin)
    c = make_client()
    assert c.post(f"/r/{slug}/beitreten", {"name": "A", "pin": "12", "pin_repeat": "12"}).status_code == 400
    assert c.post(f"/r/{slug}/beitreten", {"name": "A", "pin": "1234", "pin_repeat": "4321"}).status_code == 400


def test_login_with_pin_and_throttle(admin, make_client):
    slug, _ = create_round(admin)
    join(make_client(), slug, "Anna", pin="geheim")

    other = make_client()
    assert other.post(f"/r/{slug}/login", {"name": "anna", "pin": "falsch"}).status_code == 401
    resp = other.post(f"/r/{slug}/login", {"name": "Anna", "pin": "geheim"})
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/ich")

    attacker = make_client()
    for _ in range(5):
        attacker.post(f"/r/{slug}/login", {"name": "Anna", "pin": "0000"})
    assert attacker.post(f"/r/{slug}/login", {"name": "Anna", "pin": "geheim"}).status_code == 429


def reset_pin(admin, round_id, name):
    """Setzt die PIN zurück und gibt die angezeigte Einmal-PIN zurück."""
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    pid = re.search(rf"<td>{name}.*?/teilnehmer/(\d+)/pin", detail, re.S).group(1)
    resp = admin.post(f"/admin/runde/{round_id}/teilnehmer/{pid}/pin")
    assert resp.status_code == 200
    return re.search(r'class="one-time-pin-code">(\d{6})<', resp.get_data(as_text=True)).group(1)


def test_admin_reset_pin_forces_own_pin(admin, make_client):
    slug, round_id = create_round(admin)
    anna = make_client()
    join(anna, slug, "Anna", pin="alt1")
    anna.post(f"/r/{slug}/wunschzettel", {"wishlist": "Ein Buch"})

    one_time = reset_pin(admin, round_id, "Anna")
    assert "wartet auf neue PIN" in admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)

    # Alte Sitzung ist abgemeldet, alte PIN ungültig.
    assert anna.get(f"/r/{slug}/ich").headers["Location"].endswith(f"/r/{slug}")
    c = make_client()
    assert c.post(f"/r/{slug}/login", {"name": "Anna", "pin": "alt1"}).status_code == 401

    # Mit der Einmal-PIN kommt man nur bis zur "Eigene PIN wählen"-Seite.
    assert c.post(f"/r/{slug}/login", {"name": "Anna", "pin": one_time}).status_code == 302
    page = c.get(f"/r/{slug}/ich").get_data(as_text=True)
    assert "Eigene PIN wählen" in page and "Ein Buch" not in page
    c.post(f"/r/{slug}/wunschzettel", {"wishlist": "gehackt"})

    # Die Einmal-PIN selbst oder unpassende Wiederholung werden abgelehnt.
    assert c.post(f"/r/{slug}/neue-pin", {"pin": one_time, "pin_repeat": one_time}).status_code == 400
    assert c.post(f"/r/{slug}/neue-pin", {"pin": "meins1", "pin_repeat": "meins2"}).status_code == 400

    assert c.post(f"/r/{slug}/neue-pin", {"pin": "meins1", "pin_repeat": "meins1"}).status_code == 302
    page = c.get(f"/r/{slug}/ich").get_data(as_text=True)
    assert "Ein Buch" in page and "gehackt" not in page  # Wunschzettel unverändert
    assert "wartet auf neue PIN" not in admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)

    # Einmal-PIN gilt nicht mehr, die eigene schon.
    other = make_client()
    assert other.post(f"/r/{slug}/login", {"name": "Anna", "pin": one_time}).status_code == 401
    assert other.post(f"/r/{slug}/login", {"name": "Anna", "pin": "meins1"}).status_code == 302


def test_own_pin_change_logs_out_other_devices(admin, make_client):
    slug, round_id = create_round(admin)
    join(make_client(), slug, "Anna", pin="alt1")
    one_time = reset_pin(admin, round_id, "Anna")
    phone, laptop = make_client(), make_client()
    for c in (phone, laptop):
        c.post(f"/r/{slug}/login", {"name": "Anna", "pin": one_time})
    phone.post(f"/r/{slug}/neue-pin", {"pin": "meins1", "pin_repeat": "meins1"})
    assert phone.get(f"/r/{slug}/ich").status_code == 200
    assert laptop.get(f"/r/{slug}/ich").status_code == 302


def test_reset_pin_lifts_lockout(admin, make_client):
    slug, round_id = create_round(admin)
    join(make_client(), slug, "Anna", pin="alt1")
    c = make_client()
    for _ in range(5):
        c.post(f"/r/{slug}/login", {"name": "Anna", "pin": "0000"})
    assert c.post(f"/r/{slug}/login", {"name": "Anna", "pin": "alt1"}).status_code == 429
    one_time = reset_pin(admin, round_id, "Anna")
    assert c.post(f"/r/{slug}/login", {"name": "Anna", "pin": one_time}).status_code == 302


def test_reset_pin_requires_admin(admin, make_client):
    slug, round_id = create_round(admin)
    join(make_client(), slug, "Anna")
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    pid = re.search(r"/teilnehmer/(\d+)/pin", detail).group(1)
    assert make_client().post(f"/admin/runde/{round_id}/teilnehmer/{pid}/pin").status_code == 302


def test_old_session_format_still_works(app, admin, make_client):
    """Sitzungen von vor dem Update (nur ID gespeichert) bleiben angemeldet."""
    slug, round_id = create_round(admin)
    c = make_client()
    join(c, slug, "Anna")
    with c.c.session_transaction() as sess:
        pid = sess["rounds"][str(round_id)][0]
        sess["rounds"] = {str(round_id): pid}
    assert c.get(f"/r/{slug}/ich").status_code == 200


def test_participant_leave_and_admin_remove(admin, make_client):
    slug, round_id = create_round(admin)
    c = make_client()
    join(c, slug, "Anna")
    c.post(f"/r/{slug}/austreten")
    assert "<td>Anna</td>" not in admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)

    join(make_client(), slug, "Ben")
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    pid = re.search(r"/teilnehmer/(\d+)/entfernen", detail).group(1)
    admin.post(f"/admin/runde/{round_id}/teilnehmer/{pid}/entfernen")
    assert "<td>Ben</td>" not in admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)


def test_html_is_escaped(admin, make_client):
    slug, _ = create_round(admin, name="<script>alert(1)</script>")
    page = make_client().get(f"/r/{slug}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page


def test_multiple_rounds_are_separate(admin, make_client):
    slug1, _ = create_round(admin, "Familie")
    slug2, _ = create_round(admin, "Freunde")
    c = make_client()
    join(c, slug1, "Anna")
    # In Runde 2 ist Anna nicht angemeldet
    assert c.get(f"/r/{slug2}/ich").status_code == 302
    assert join(make_client(), slug2, "Anna").status_code == 302


def test_unknown_round_404(make_client):
    assert make_client().get("/r/gibtsnicht").status_code == 404


def test_public_url_used_for_links(app, admin):
    app.config["PUBLIC_URL"] = "https://beispiel-link.trycloudflare.com"
    slug, round_id = create_round(admin)
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    assert f"https://beispiel-link.trycloudflare.com/r/{slug}" in detail
