#!/bin/sh
set -e

echo "Checking the env contract..."
python manage.py check_env

echo "Running migrations..."
# Fail loudly if a model change was not committed as a migration.
python manage.py makemigrations --check --noinput
python manage.py migrate --noinput

echo "Starting Gunicorn..."
exec gunicorn --bind 0.0.0.0:80 project.wsgi:application
