#!/usr/bin/env bash
# Render build script.
# Runs on every deploy. Keep it idempotent — Render re-runs it on each push.
set -o errexit

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

python manage.py collectstatic --noinput
python manage.py makemigrations --noinput
python manage.py migrate --noinput
python manage.py createcachetable

# Idempotent: creates the superuser only if it does not already exist.
# Reads DJANGO_SUPERUSER_USERNAME / EMAIL / PASSWORD from the environment.
python manage.py createsuperuser_prod
