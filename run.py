"""Startet die Wichtel-Maschine und (optional) einen Cloudflare-Schnell-Tunnel.

    python run.py              # Server + öffentlicher Link über Cloudflare
    python run.py --no-tunnel  # nur lokal (http://127.0.0.1:8080)
    python run.py --lan        # zusätzlich im Heimnetz erreichbar (gleiches WLAN)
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
TUNNEL_LOG = INSTANCE / "cloudflared.log"
DOWNLOAD_BASE = "https://github.com/cloudflare/cloudflared/releases/latest/download/"
# Schnell-Tunnel-Adressen sehen aus wie https://wort-wort-wort.trycloudflare.com
TUNNEL_URL_RE = re.compile(r"https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com")


def banner(lines):
    width = max(len(line) for line in lines) + 4
    print("\n" + "=" * width)
    for line in lines:
        print("  " + line)
    print("=" * width + "\n", flush=True)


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
        print("Automatischer Download ist für dieses System nicht verfügbar.")
        print("Installiere cloudflared z. B. mit 'brew install cloudflared' und starte neu.")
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
        print(f"\nDownload fehlgeschlagen: {exc}")
        tmp.unlink(missing_ok=True)
        return None
    print()
    tmp.replace(target)
    if platform.system() != "Windows":
        target.chmod(0o755)
    print(f"cloudflared gespeichert unter {target}")
    return str(target)


# --- Tunnel -----------------------------------------------------------------


def start_tunnel(exe, port, app, on_url):
    INSTANCE.mkdir(exist_ok=True)
    log = open(TUNNEL_LOG, "w", encoding="utf-8", errors="replace")
    proc = subprocess.Popen(
        [exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def reader():
        found = False
        for line in proc.stdout:
            log.write(line)
            log.flush()
            if not found:
                match = TUNNEL_URL_RE.search(line)
                if match:
                    found = True
                    app.config["PUBLIC_URL"] = match.group(0)
                    on_url(match.group(0))
        log.close()

    threading.Thread(target=reader, daemon=True).start()
    return proc


def watch_tunnel(proc, app, timeout=45):
    def watcher():
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if app.config.get("PUBLIC_URL"):
                return
            if proc.poll() is not None:
                print(f"\n[!] cloudflared wurde beendet (Code {proc.returncode}). Details: {TUNNEL_LOG}\n", flush=True)
                return
            time.sleep(0.5)
        print(f"\n[!] Noch kein öffentlicher Link nach {timeout} s. Läuft dein Internet? Details: {TUNNEL_LOG}\n", flush=True)

    threading.Thread(target=watcher, daemon=True).start()


def lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # kein echter Verbindungsaufbau, nur Routing
            return s.getsockname()[0]
    except OSError:
        return None


# --- Hauptprogramm ----------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="Wichtel-Maschine starten")
    parser.add_argument("--no-tunnel", action="store_true", help="keinen öffentlichen Cloudflare-Link erzeugen")
    parser.add_argument("--lan", action="store_true", help="auch im lokalen Netzwerk (WLAN) erreichbar machen")
    parser.add_argument("--port", type=int, help="Port des lokalen Servers (Standard: aus config.json oder 8080)")
    args = parser.parse_args()

    config_path = INSTANCE / "config.json"
    if not config_path.exists():
        print("Noch nicht eingerichtet. Bitte zuerst 'python manage.py init' ausführen (oder start.bat nutzen).")
        return 1
    with open(config_path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    port = args.port or int(cfg.get("port", 8080))

    from waitress import serve

    from wichtel import create_app

    app = create_app()
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    local_url = f"http://127.0.0.1:{port}"

    tunnel = None
    if not args.no_tunnel:
        exe = find_cloudflared() or download_cloudflared()
        if exe is None:
            print("[!] Ohne cloudflared gibt es keinen öffentlichen Link. Starte nur lokal.\n")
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
                ])

            print("Starte Cloudflare-Tunnel … (das dauert ein paar Sekunden)", flush=True)
            tunnel = start_tunnel(exe, port, app, announce)
            watch_tunnel(tunnel, app)

    lines = [f"Server läuft lokal auf {local_url}", f"Admin-Bereich:  {local_url}/admin"]
    if args.lan:
        ip = lan_ip()
        if ip:
            lines.append(f"Im WLAN:        http://{ip}:{port}")
    if tunnel is None:
        lines.append("Beenden mit Strg+C.")
        banner(lines)
    else:
        print("\n".join(lines), flush=True)

    try:
        serve(app, host=host, port=port, threads=8, ident="wichtel")
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        print(f"\n[!] Server konnte nicht starten: {exc}")
        print(f"    Ist Port {port} schon belegt? Läuft die Wichtel-Maschine vielleicht schon in einem anderen Fenster?")
        return 1
    finally:
        if tunnel is not None and tunnel.poll() is None:
            tunnel.terminate()
            try:
                tunnel.wait(timeout=5)
            except subprocess.TimeoutExpired:
                tunnel.kill()
        print("\nWichtel-Maschine beendet. Bis bald!")
    return 0


if __name__ == "__main__":
    os.chdir(ROOT)
    sys.exit(main())
