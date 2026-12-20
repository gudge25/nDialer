#!/bin/bash
set -euo pipefail

# lua/libs/settings.lua is this project's DB-connection config for the
# Lua side (the equivalent of newfies_dialer/settings_local.py) - listener.lua
# and the dialplan scripts read DBHOST/DBNAME/DBUSER/DBPASS/DBPORT from it.
cat > /usr/share/newfies-lua/libs/settings.lua <<EOF
DBHOST = '${DBHOST:-127.0.0.1}'
DBNAME = '${DBNAME:-newfies}'
DBUSER = '${DBUSER:-newfies}'
DBPASS = '${DBPASS:-}'
DBPORT = ${DBPORT:-5432}
TTS_ENGINE = '${TTS_ENGINE:-flite}'
EOF

# event_socket.conf.xml ships with listen-ip=127.0.0.1 - fine when Django/
# Celery run on the same host, but here they're in separate containers on
# a bridge network reaching this host-networked container via
# host.docker.internal, so ESL needs to listen on all interfaces. The
# password is exposed beyond localhost as a result, so it must not stay at
# the "ClueCon" default in any real deployment.
sed -i \
    -e "s#<param name=\"listen-ip\" value=\"127.0.0.1\"/>#<param name=\"listen-ip\" value=\"${ESL_LISTEN_IP:-0.0.0.0}\"/>#" \
    -e "s#<param name=\"password\" value=\"ClueCon\"/>#<param name=\"password\" value=\"${ESL_SECRET:-ClueCon}\"/>#" \
    /etc/freeswitch/autoload_configs/event_socket.conf.xml

# Stock FreeSWITCH ships SIP users 1000-1019 whose password is the global
# `default_password` (1234) and which are allowed to dial international
# numbers (toll_allow) through the default dialplan. With SIP reachable from
# the internet (network_mode: host) these get found by scanners within hours
# and used for toll fraud. nDialer originates calls through gateways via ESL
# and does not use these users, so: (1) refuse to start with the default
# password, (2) set a real one, (3) remove the stock users.
if [ -z "${FS_DEFAULT_PASSWORD:-}" ] || [ "${FS_DEFAULT_PASSWORD}" = "1234" ]; then
    echo "FATAL: FS_DEFAULT_PASSWORD must be set (and not 1234). Generate one with: openssl rand -hex 16" >&2
    exit 1
fi
if ! printf '%s' "${FS_DEFAULT_PASSWORD}" | grep -Eq '^[A-Za-z0-9._~-]{16,}$'; then
    echo "FATAL: FS_DEFAULT_PASSWORD must be 16+ characters from [A-Za-z0-9._~-]. Generate one with: openssl rand -hex 16" >&2
    exit 1
fi
sed -i -e "s#default_password=[^\"]*#default_password=${FS_DEFAULT_PASSWORD}#" /etc/freeswitch/vars.xml

if [ "${FS_REMOVE_STOCK_USERS:-1}" = "1" ]; then
    rm -f /etc/freeswitch/directory/default/10[01][0-9].xml \
          /etc/freeswitch/directory/default/brian.xml \
          /etc/freeswitch/directory/default/example.com.xml \
          /etc/freeswitch/directory/default/skinny-example.xml
fi

mkdir -p /usr/local/freeswitch/log /usr/local/freeswitch/db /usr/local/freeswitch/recordings
chown -R freeswitch:freeswitch /usr/local/freeswitch/log /usr/local/freeswitch/db /usr/local/freeswitch/recordings /usr/share/newfies-lua/libs/settings.lua

exec "$@"
