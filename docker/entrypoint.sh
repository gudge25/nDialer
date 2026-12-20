#!/bin/bash
set -euo pipefail

DJANGO_SETTINGS_MODULE="newfies_dialer.settings_docker"
export DJANGO_SETTINGS_MODULE

cd /usr/share/newfies

# shellcheck source=docker/superuser_env.sh
. /usr/local/bin/superuser_env.sh

# Fail fast (before touching the database) if the optional admin bootstrap is
# enabled with missing or weak credentials. Only the service that runs
# migrations also bootstraps the superuser.
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    check_superuser_env || exit 1
fi

echo "Waiting for PostgreSQL at ${POSTGRES_HOST:-db}:${POSTGRES_PORT:-5432}..."
python <<'PYEOF'
import os
import socket
import time

host = os.environ.get('POSTGRES_HOST', 'db')
port = int(os.environ.get('POSTGRES_PORT', '5432'))

for _ in range(60):
    try:
        socket.create_connection((host, port), timeout=2).close()
        break
    except socket.error:
        time.sleep(2)
else:
    raise SystemExit('Timed out waiting for PostgreSQL at %s:%s' % (host, port))
PYEOF
echo "PostgreSQL is up."

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    python manage.py migrate --noinput
    python manage.py collectstatic --noinput

    # install/newfies-dialer-functions.sh (func_django_newfiesdialer_install)
    # loads these same fixtures as part of a normal bare-metal install - none
    # of them are named `initial_data`, so syncdb/migrate never loads them
    # automatically. Without this, every tenant's UserProfile.dialersetting
    # has nothing to point at.
    python manage.py loaddata appointment/fixtures/default_appointment.json
    python manage.py loaddata dialer_gateway/fixtures/default_dialer_gateway.json
    python manage.py loaddata dialer_settings/fixtures/default_dialer_settings.json

    # One-time bootstrap of the first /admin/ superuser. It is OFF by default
    # and there is no built-in password: with CREATE_DEFAULT_SUPERUSER=true,
    # DEFAULT_SUPERUSER_PASSWORD must be provided (validated above). An
    # existing account is never modified, so restarting the container cannot
    # reset a password that was changed afterwards. After the first start,
    # set CREATE_DEFAULT_SUPERUSER=false and remove the password from .env.
    if [ "${CREATE_DEFAULT_SUPERUSER:-false}" = "true" ]; then
        # Plain `python`, not `manage.py shell` - the latter always drives an
        # InteractiveConsole (even fed via heredoc/non-tty stdin), which
        # requires a blank line to close every multi-line block; get that
        # wrong and it silently mis-parses instead of erroring loudly.
        DEFAULT_SUPERUSER_USERNAME="${DEFAULT_SUPERUSER_USERNAME:-admin}" \
        DEFAULT_SUPERUSER_PASSWORD="${DEFAULT_SUPERUSER_PASSWORD}" \
        DEFAULT_SUPERUSER_EMAIL="${DEFAULT_SUPERUSER_EMAIL:-admin@example.com}" \
        python <<'PYEOF'
import os

import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'newfies_dialer.settings_docker')
django.setup()

from django.contrib.auth.models import User

username = os.environ['DEFAULT_SUPERUSER_USERNAME']
password = os.environ['DEFAULT_SUPERUSER_PASSWORD']
email = os.environ['DEFAULT_SUPERUSER_EMAIL']

# This account is for /admin/ (configuring the system) - it deliberately
# has no UserProfile/DialerSetting, since it isn't meant to use the
# customer-facing frontend as a tenant. Seeing the "settings are not
# configured properly" banner there is expected, not a bug.
existing = User.objects.filter(username=username).first()
if existing is not None:
    # Never modify an existing account, but do not report success if it
    # cannot actually be used to log in to /admin/ (name collision with a
    # regular, staff-less or deactivated user).
    if existing.is_superuser and existing.is_staff and existing.is_active:
        print('Superuser %r already exists - leaving it unchanged' % username)
    else:
        import sys
        sys.stderr.write(
            'ERROR: user %r already exists but is not an active superuser; '
            'refusing to change it. Pick another DEFAULT_SUPERUSER_USERNAME or '
            'fix the account, or set CREATE_DEFAULT_SUPERUSER=false.\n' % username)
        sys.exit(1)
else:
    user = User(username=username, email=email, is_staff=True, is_superuser=True, is_active=True)
    user.set_password(password)
    user.save()
    print('Created default superuser %r' % username)
PYEOF
    fi
fi

exec "$@"
