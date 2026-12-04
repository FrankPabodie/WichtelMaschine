#!/usr/bin/env sh
# Wichtel-Maschine starten (Linux/macOS). Optionen gehen an run.py, z. B.: ./start.sh --no-tunnel
set -e
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
    echo "Erster Start: richte Python-Umgebung ein ..."
    python3 -m venv .venv
fi

echo "Pruefe Abhaengigkeiten ..."
.venv/bin/python -m pip install --disable-pip-version-check -q -r requirements.txt
.venv/bin/python manage.py init
exec .venv/bin/python run.py "$@"
