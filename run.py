"""Startet die Wichtel-Maschine und (optional) einen Cloudflare-Schnell-Tunnel.

    python run.py              # Server + öffentlicher Link über Cloudflare
    python run.py --no-tunnel  # nur lokal (http://127.0.0.1:8080)
    python run.py --lan        # zusätzlich im Heimnetz erreichbar (gleiches WLAN)

Aufbau: Dieses Programm hält den Tunnel offen und startet den eigentlichen Webserver
als Unterprozess. Ändert sich Python-Code, wird nur der Webserver neu gestartet –
der öffentliche Link bleibt gleich und alle bleiben angemeldet. HTML/CSS/JS-Änderungen
gelten sofort, ganz ohne Neustart.
"""

import argparse
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BIN_DIR = ROOT / "bin"
INSTANCE = ROOT / "instance"
CODE_DIR = ROOT / "wichtel"
TUNNEL_LOG = INSTANCE / "cloudflared.log"
PUBLIC_URL_FILE = INSTANCE / "public_url.txt"
DOWNLOAD_BASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
# Schnell-Tunnel-Adressen sehen aus wie https://wort-wort-wort.trycloudflare.com
TUNNEL_URL_RE = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")


def say(text=""):
    print(text, flush=True)


def banner(lines):
    width = max(len(line) for line in lines) + 4
    say("\n" + "=" * width)
    for line in lines:
        say("  " + line)
    say("=" * width + "\n")


# --- cloudflared besorgen ---------------------------------------------------


def cloudflared_asset():
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Windows":
        return "cloudflared-windows-amd64.exe" if machine in ("amd64", "x86_64", "arm64") else "cloudflared-windows-386.exe"
    if system == "Linux":
        if machine in ("x86_64", "amd64"):
            return "cloudflared-linux-amd64"
        if machine in ("aarch64", "arm64"):
            return "cloudflared-linux-arm64"
        if machine.startswith("arm"):
            return "cloudflared-linux-arm"
    return None  # macOS & Co.: bitte per Paketmanager installieren


def local_cloudflared_path():
    return BIN_DIR / ("cloudflared.exe" if platform.system() == "Windows" else "cloudflared")


def find_cloudflared():
    on_path = shutil.which("cloudflared")
    if on_path:
        return on_path
    local = local_cloudflared_path()
    return str(local) if local.exists() else None


def download_cloudflared():
    asset = cloudflared_asset()
    if asset is None:
        say("Automatischer Download ist für dieses System nicht verfügbar.")
        say("Installiere cloudflared z. B. mit 'brew install cloudflared' und starte neu.")
        return None
    answer = input("cloudflared (für den öffentlichen Link) fehlt. Jetzt von GitHub herunterladen? (~60 MB) [J/n] ")
    if answer.strip().lower() not in ("", "j", "ja", "y", "yes"):
        return None
    BIN_DIR.mkdir(exist_ok=True)
    target = local_cloudflared_path()
    tmp = target.with_suffix(".download")

    def progress(blocks, block_size, total):
        if total > 0:
            pct = min(100, blocks * block_size * 100 // total)
            print(f"\r  Lade herunter … {pct:3d} %", end="", flush=True)

    try:
        urllib.request.urlretrieve(DOWNLOAD_BASE + asset, tmp, reporthook=progress)
    except OSError as exc:
        say(f"\nDownload fehlgeschlagen: {exc}")
        tmp.unlink(missing_ok=True)
        return None
    say()
    tmp.replace(target)
    if platform.system() != "Windows":
        target.chmod(0o755)
    say(f"cloudflared gespeichert unter {target}")
    return str(target)


# --- Tunnel -----------------------------------------------------------------


class Tunnel:
    def __init__(self, exe, port, on_url):
        self.url = None
        INSTANCE.mkdir(exist_ok=True)
        self._log = open(TUNNEL_LOG, "w", encoding="utf-8", errors="replace")
        self.proc = subprocess.Popen(
            [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self._on_url = on_url
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._watch, daemon=True).start()

    def _read(self):
        for line in self.proc.stdout:
            self._log.write(line)
            self._log.flush()
            if self.url is None:
                match = TUNNEL_URL_RE.search(line)
                if match:
                    self.url = match.group(0)
                    PUBLIC_URL_FILE.write_text(self.url, encoding="utf-8")
                    self._on_url(self.url)
        self._log.close()

    def _watch(self, timeout=45):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.url:
                return
            if self.proc.poll() is not None:
                say(f"\n[!] cloudflared wurde beendet (Code {self.proc.returncode}). Details: {TUNNEL_LOG}\n")
                return
            time.sleep(0.5)
        say(f"\n[!] Noch kein öffentlicher Link nach {timeout} s. Läuft dein Internet? Details: {TUNNEL_LOG}\n")

    def stop(self):
        stop_process(self.proc)


def stop_process(proc):
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


# --- Webserver als Unterprozess ---------------------------------------------


class WebServer:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.proc = None
        self.crash_reported = False

    def start(self):
        self.proc = subprocess.Popen(
            [sys.executable, str(ROOT / "run.py"), "--worker", "--host", self.host, "--port", str(self.port)],
            cwd=str(ROOT),
            stdin=subprocess.DEVNULL,  # Enter-Tasten gehören dem Hauptprozess
        )
        self.crash_reported = False

    def restart(self):
        stop_process(self.proc)
        self.start()

    def stop(self):
        stop_process(self.proc)

    def crashed(self):
        return self.proc is not None and self.proc.poll() is not None


def code_snapshot():
    """Änderungszeiten aller Python-Dateien der App (Vorlagen/CSS brauchen keinen Neustart)."""
    snapshot = {}
    for path in CODE_DIR.rglob("*.py"):
        try:
            snapshot[str(path)] = path.stat().st_mtime
        except OSError:
            pass
    return snapshot


def read_enter_presses(flag):
    """Enter im Konsolenfenster = Webserver neu starten."""
    try:
        for _line in sys.stdin:
            flag.set()
    except (OSError, ValueError):
        pass


def supervise(server, auto_reload):
    restart_requested = threading.Event()
    threading.Thread(target=read_enter_presses, args=(restart_requested,), daemon=True).start()

    snapshot = code_snapshot()
    changed_at = None
    while True:
        time.sleep(0.5)

        if restart_requested.is_set():
            restart_requested.clear()
            say("↻ Webserver wird neu gestartet (Link bleibt gleich) …")
            server.restart()
            snapshot = code_snapshot()
            continue

        if auto_reload:
            current = code_snapshot()
            if current != snapshot:
                snapshot = current
                changed_at = time.monotonic()  # warten, bis keine weiteren Änderungen kommen
            elif changed_at is not None and time.monotonic() - changed_at > 1.5:
                changed_at = None
                say("↻ Code geändert – Webserver wird neu gestartet (Link bleibt gleich) …")
                server.restart()

        if server.crashed() and not server.crash_reported:
            server.crash_reported = True
            say("\n[!] Der Webserver ist abgestürzt (Fehler siehe oben).")
            say("    Er startet automatisch neu, sobald der Code geändert wird – oder drücke Enter.\n")


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # kein echter Verbindungsaufbau, nur Routing
            return s.getsockname()[0]
    except OSError:
        return None


# --- Worker: der eigentliche Webserver --------------------------------------


def run_worker(host, port):
    from waitress import create_server

    from wichtel import create_app

    app = create_app()
    deadline = time.monotonic() + 15
    while True:
        try:
            server = create_server(app, host=host, port=port, threads=8, ident="wichtel")
            break
        except OSError as exc:
            # Nach einem Neustart ist der Port manchmal noch kurz belegt.
            if time.monotonic() > deadline:
                say(f"\n[!] Server konnte nicht starten: {exc}")
                say(f"    Ist Port {port} schon belegt? Läuft die Wichtel-Maschine vielleicht schon in einem anderen Fenster?")
                return 1
            time.sleep(0.5)
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    return 0


# --- Hauptprogramm ----------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="Wichtel-Maschine starten")
    parser.add_argument("--no-tunnel", action="store_true", help="keinen öffentlichen Cloudflare-Link erzeugen")
    parser.add_argument("--lan", action="store_true", help="auch im lokalen Netzwerk (WLAN) erreichbar machen")
    parser.add_argument("--port", type=int, help="Port des lokalen Servers (Standard: aus config.json oder 8080)")
    parser.add_argument("--no-reload", action="store_true", help="bei Code-Änderungen nicht automatisch neu starten")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--host", default="127.0.0.1", help=argparse.SUPPRESS)
    args = parser.parse_args()

    config_path = INSTANCE / "config.json"
    if not config_path.exists():
        say("Noch nicht eingerichtet. Bitte zuerst 'python manage.py init' ausführen (oder start.bat nutzen).")
        return 1
    with open(config_path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    port = args.port or int(cfg.get("port", 8080))

    if args.worker:
        return run_worker(args.host, port)

    host = "0.0.0.0" if args.lan else "127.0.0.1"
    local_url = f"http://127.0.0.1:{port}"
    PUBLIC_URL_FILE.unlink(missing_ok=True)

    tunnel = None
    if not args.no_tunnel:
        exe = find_cloudflared() or download_cloudflared()
        if exe is None:
            say("[!] Ohne cloudflared gibt es keinen öffentlichen Link. Starte nur lokal.\n")
        else:
            def announce(url):
                banner([
                    "Die Wichtel-Maschine ist online!",
                    "",
                    f"Admin-Bereich:   {url}/admin",
                    f"Lokal:           {local_url}",
                    "",
                    "Die Einladungslinks findest du im Admin-Bereich bei der jeweiligen Runde.",
                    "Fenster offen lassen! Beenden mit Strg+C.",
                    "Enter = Webserver neu starten (der Link bleibt gleich).",
                ])

            say("Starte Cloudflare-Tunnel … (das dauert ein paar Sekunden)")
            tunnel = Tunnel(exe, port, announce)

    server = WebServer(host, port)
    server.start()

    lines = [f"Server läuft lokal auf {local_url}", f"Admin-Bereich:  {local_url}/admin"]
    if args.lan:
        ip = lan_ip()
        if ip:
            lines.append(f"Im WLAN:        http://{ip}:{port}")
    if tunnel is None:
        lines += ["Beenden mit Strg+C. Enter = Webserver neu starten."]
        banner(lines)
    else:
        say("\n".join(lines))

    try:
        supervise(server, auto_reload=not args.no_reload)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        if tunnel is not None:
            tunnel.stop()
        PUBLIC_URL_FILE.unlink(missing_ok=True)
        say("\nWichtel-Maschine beendet. Bis bald!")
    return 0


if __name__ == "__main__":
    os.chdir(ROOT)
    sys.exit(main())
