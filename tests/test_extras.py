"""Tests für Countdown, Musik, Tunnel-Link-Datei und die versteckten Überraschungen."""

import re
from datetime import date

import pytest

from tests.test_app import create_round, join
from wichtel import countdown
from wichtel.easter import wishlist_reaction


@pytest.mark.parametrize(
    "event, kind, days",
    [
        ("2026-12-24", "future", 20),
        ("2026-12-05", "tomorrow", 1),
        ("2026-12-04", "today", 0),
        ("2026-12-01", "past", -3),
    ],
)
def test_countdown(event, kind, days):
    result = countdown(event, today=date(2026, 12, 4))
    assert result["kind"] == kind and result["days"] == days


@pytest.mark.parametrize("value", ["", None, "kein-datum"])
def test_countdown_without_valid_date(value):
    assert countdown(value) is None


def test_countdown_shown_on_round_page(admin, make_client):
    slug, _ = create_round(admin)  # Datum 2026-12-20
    page = make_client().get(f"/r/{slug}").get_data(as_text=True)
    assert 'class="countdown' in page


@pytest.mark.parametrize(
    "text, rain_contains",
    [
        ("Ein MTG Booster wäre toll", "🃏"),
        ("Magic: The Gathering Karten", "🃏"),
        ("Commander-Deck oder EDH Sachen", "🃏"),
        ("Black Lotus bitte", "🃏"),
        ("Neuer Lötkolben", "🦎"),
        ("Irgendwas mit GTNH", "⛏"),
        ("Kohle", "🪨"),
        ("Warme Socken", "🧦"),
        ("Weltfrieden", "🕊"),
    ],
)
def test_wishlist_keywords(text, rain_contains):
    reaction = wishlist_reaction("", text)
    assert reaction is not None and rain_contains in reaction.rain


@pytest.mark.parametrize("text", ["Ein gutes Buch", "Schokolade", "Tee und Kekse", "Imagination"])
def test_wishlist_normal_text_has_no_reaction(text):
    assert wishlist_reaction("", text) is None


def test_wishlist_reaction_only_for_new_keywords():
    assert wishlist_reaction("Socken", "Socken und ein Buch") is None


def test_wishlist_egg_flash(admin, make_client):
    slug, _ = create_round(admin)
    c = make_client()
    join(c, slug, "Anna")
    page = c.post(f"/r/{slug}/wunschzettel", {"wishlist": "Ein Booster"}, follow_redirects=True).get_data(as_text=True)
    assert 'class="flash flash-egg"' in page and 'data-rain="🃏' in page
    page = c.post(f"/r/{slug}/wunschzettel", {"wishlist": "Ein Buch"}, follow_redirects=True).get_data(as_text=True)
    assert "flash-egg" not in page and "Wunschzettel gespeichert." in page


def test_404_lötlurche(make_client):
    resp = make_client().get("/gibt/es/nicht")
    assert resp.status_code == 404
    assert "Die Lötlurche haben wieder zugeschlagen!" in resp.get_data(as_text=True)


def test_music_button_only_with_files(app, make_client):
    page = make_client().get("/").get_data(as_text=True)
    assert "music-toggle" not in page

    music_dir = app.config["MUSIC_DIR"]
    import os

    os.makedirs(music_dir)
    for name in ("b.mp3", "a.ogg", "notiz.txt"):
        open(os.path.join(music_dir, name), "w").close()
    page = make_client().get("/").get_data(as_text=True)
    assert "music-toggle" in page
    tracks = re.search(r'id="music-tracks">(.*?)</script>', page).group(1)
    assert "a.ogg" in tracks and "b.mp3" in tracks and "notiz" not in tracks


def test_public_url_file_used_for_links(app, admin):
    with open(app.config["PUBLIC_URL_FILE"], "w", encoding="utf-8") as fh:
        fh.write("https://aus-der-datei.trycloudflare.com\n")
    slug, round_id = create_round(admin)
    detail = admin.get(f"/admin/runde/{round_id}").get_data(as_text=True)
    assert f"https://aus-der-datei.trycloudflare.com/r/{slug}" in detail
    assert "Kein Tunnel aktiv" not in detail


def test_static_files_revalidated(make_client):
    resp = make_client().get("/static/app.js")
    assert resp.headers["Cache-Control"] == "no-cache"
