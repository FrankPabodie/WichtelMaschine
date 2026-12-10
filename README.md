# 🎁 Wichtel-Maschine

Eine kleine Website zum Wichteln mit Freunden, die du **selbst auf deinem PC hostest**.
Über einen kostenlosen Cloudflare-Tunnel bekommst du einen öffentlichen Link, den du in
eure Gruppe schickst – keine Router-Einstellungen, kein Konto, kein Hosting nötig.

## Funktionen

- **Mehrere Wichtelrunden** gleichzeitig (z. B. Familie und Freunde)
- **Ein Einladungslink pro Runde**: Jeder trägt sich selbst mit Name und PIN ein
- **Wunschzettel**: sieht nur die Person, die dich gezogen hat
- **Budget, Datum und Infos** zur Bescherung für alle sichtbar
- **Auslosung per Knopfdruck**: Niemand zieht sich selbst, alle sind in einem großen Kreis verbunden
- **Du als Admin kannst mitspielen**: Die Zuteilung bleibt auch für dich verborgen.
  Nur wenn du willst (z. B. zur Kontrolle in einer Runde, in der du nicht mitmachst),
  kannst du sie nach einer Warnung bewusst aufdecken.
- PIN vergessen? Als Admin setzt du sie zurück und gibst eine Einmal-PIN weiter – damit wählt die Person beim nächsten Login selbst eine neue PIN, die nur sie kennt.
- **Countdown** bis zur Bescherung, **Aufdeck-Animation** mit Konfetti
- **Schnee** zum Einschalten (❄️ unten rechts) und **Dark Mode** (folgt der Geräte-Einstellung)
- **Hintergrundmusik** aus deinen eigenen Dateien (siehe unten)
- … und ein paar versteckte Überraschungen 🤫

## Voraussetzungen

- **Python 3.10 oder neuer** ([python.org/downloads](https://www.python.org/downloads/) – beim Installieren „Add python.exe to PATH“ anhaken)
- Internetverbindung
- `cloudflared` – wird beim ersten Start **automatisch angeboten und heruntergeladen**
  (alternativ selbst installieren: `winget install --id Cloudflare.cloudflared`)

## Starten

**Windows:** Doppelklick auf **`start.bat`**
**Linux/macOS:** `./start.sh`

Beim ersten Start passiert automatisch:

1. Eine virtuelle Python-Umgebung (`.venv`) wird angelegt und Flask/Waitress installiert.
2. Du legst dein **Admin-Passwort** fest (mind. 8 Zeichen).
3. `cloudflared` wird heruntergeladen (falls nicht vorhanden).
4. Der Server startet und zeigt dir den **öffentlichen Link** an, z. B.

   ```
   Die Wichtel-Maschine ist online!
   Admin-Bereich:   https://irgendwas-zufaelliges.trycloudflare.com/admin
   ```

**Das Fenster muss offen bleiben**, solange deine Freunde die Seite nutzen sollen.
Beenden mit `Strg+C`.

### Änderungen im laufenden Betrieb

Der öffentliche Link bleibt gleich, solange das Fenster offen ist – auch wenn du am Code
etwas änderst:

- **HTML, CSS, JavaScript, Musik** (`wichtel/templates`, `wichtel/static`): gelten sofort,
  Seite im Browser neu laden genügt.
- **Python-Code** (`wichtel/*.py`): Der Webserver startet automatisch neu (1–2 Sekunden
  Pause). Link und Anmeldungen bleiben erhalten. Mit **Enter** im Fenster kannst du den
  Neustart auch von Hand auslösen.
- Nur Änderungen an `run.py` selbst brauchen einen kompletten Neustart von `start.bat`
  (dann ändert sich der Link).

### Optionen

| Befehl                     | Wirkung                                                |
| -------------------------- | ------------------------------------------------------ |
| `start.bat`                | Server + öffentlicher Link (Standard)                  |
| `start.bat --no-tunnel`    | nur lokal auf deinem PC (`http://127.0.0.1:8080`)      |
| `start.bat --lan`          | zusätzlich im eigenen WLAN erreichbar                  |
| `start.bat --port 9000`    | anderer Port                                           |
| `start.bat --no-reload`    | bei Code-Änderungen nicht automatisch neu starten      |

## Hintergrundmusik

Lege Musikdateien in den Ordner **`wichtel/static/music/`** (am besten `.mp3`; `.ogg`,
`.m4a`, `.opus` und `.wav` gehen auch). Sobald dort Dateien liegen, erscheint unten rechts
ein 🎵-Knopf und die Musik läuft als zufällige Playlist mit 30 % Lautstärke.

- Browser spielen Musik erst nach dem **ersten Antippen** der Seite ab.
- Jeder kann die Musik über den 🎵-Knopf ausschalten; das wird pro Gerät gemerkt.
- Musikdateien werden **nicht** zu Git hochgeladen, weil sie meist urheberrechtlich
  geschützt sind. Sie werden aber an alle ausgeliefert, die die Seite öffnen.

## So läuft das Wichteln ab

1. Öffne den **Admin-Bereich** (`…/admin`) und melde dich mit deinem Passwort an.
2. **Neue Runde erstellen**: Name, Budget, Datum, Infos.
3. Den **Einladungslink** der Runde kopieren und in eure Gruppe schicken.
4. Alle (auch du selbst, wenn du mitspielst) öffnen den Link, tragen **Name + PIN** ein
   und schreiben ihren **Wunschzettel**.
5. Wenn alle dabei sind (mindestens 3): im Admin-Bereich auf **„Jetzt auslosen“**.
6. Jeder öffnet den Link wieder, meldet sich an und sieht, **wen er beschenkt** –
   inklusive Wunschzettel. Wunschzettel können auch nach der Auslosung noch ergänzt werden.

## Wichtig zu wissen

- **Der Link ändert sich bei jedem Neustart.** Der kostenlose Cloudflare-Schnell-Tunnel
  vergibt jedes Mal eine neue Adresse. Deine Daten bleiben erhalten – schick nach einem
  Neustart einfach den neuen Einladungslink (steht im Admin-Bereich) in die Gruppe.
- **Dein PC muss laufen**, damit die Seite erreichbar ist. Tipp: Ruhezustand/Energiesparen
  für die Wichtel-Zeit ausschalten oder ein Zeitfenster absprechen („bis Sonntag eintragen“).
- **Alle Daten liegen lokal** im Ordner `instance/` (Datenbank `wichtel.db`, Konfiguration
  `config.json`). Dieser Ordner wird **nicht** zu Git hochgeladen. Zum Sichern einfach den
  Ordner kopieren.
- PINs und das Admin-Passwort werden nur als sichere Hashes gespeichert.

## Admin-Passwort ändern

```
.venv\Scripts\python.exe manage.py passwort
```

Danach den Server neu starten.

## Alles zurücksetzen

Server beenden und den Ordner `instance/` löschen. Beim nächsten Start legst du ein neues
Admin-Passwort fest und beginnst mit einer leeren Datenbank.

## Entwicklung

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
```

### Projektstruktur

```
├── start.bat / start.sh   Startskripte (Umgebung einrichten + run.py)
├── run.py                 startet Waitress-Server und Cloudflare-Tunnel
├── manage.py              Ersteinrichtung, Admin-Passwort ändern
├── wichtel/
│   ├── __init__.py        App-Fabrik (create_app)
│   ├── db.py              SQLite-Schema und Verbindung
│   ├── store.py           Datenzugriff (Runden, Teilnehmer, Auslosung)
│   ├── draw.py            Auslosungs-Algorithmus
│   ├── security.py        CSRF-Schutz, Login-Bremse, Header
│   ├── validation.py      Formularprüfung
│   ├── views_public.py    Seiten für Teilnehmer
│   ├── views_admin.py     Admin-Bereich
│   ├── templates/         HTML-Vorlagen (Jinja2)
│   └── static/style.css
└── tests/                 pytest-Tests
```
