#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py seed_portfolio --sync
python manage.py collectstatic --noinput
