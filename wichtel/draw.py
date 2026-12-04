"""Die eigentliche Auslosung."""

import secrets

MIN_PARTICIPANTS = 3


def make_assignment(participant_ids):
    """Gibt ein Dict {schenker_id: beschenkter_id} zurück.

    Die Teilnehmer werden kryptografisch zufällig gemischt und dann im Kreis
    verbunden (jeder beschenkt die nächste Person). So beschenkt niemand sich
    selbst, jeder bekommt genau ein Geschenk und es gibt keine Untergruppen.
    """
    ids = list(participant_ids)
    if len(ids) < MIN_PARTICIPANTS:
        raise ValueError(f"Mindestens {MIN_PARTICIPANTS} Teilnehmer nötig.")
    if len(set(ids)) != len(ids):
        raise ValueError("Doppelte Teilnehmer-IDs.")
    secrets.SystemRandom().shuffle(ids)
    return {ids[i]: ids[(i + 1) % len(ids)] for i in range(len(ids))}
