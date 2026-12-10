#!/usr/bin/env bash
set -euo pipefail
# Database and static files are prepared in the build artifact.
exec gunicorn config.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 1 --threads 4 --access-logfile - --error-logfile -
