#!/bin/sh
set -e

echo "Running migrations..."
# Fail loudly if a model change was not committed as a migration.
python manage.py makemigrations --check --noinput
python manage.py migrate --noinput

echo "Starting Gunicorn..."
exec gunicorn --bind 0.0.0.0:80 project.wsgi:application
