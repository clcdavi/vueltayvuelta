#!/bin/sh
# Levanta el juego en esta compu con lo que haya en .env
cd "$(dirname "$0")" || exit 1
if [ -f .env ]; then set -a; . ./.env; set +a; fi
exec .venv/bin/python -m flask --app app run --host "${HOST:-127.0.0.1}" --port "${PORT:-5050}"
