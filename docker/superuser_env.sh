#!/bin/bash
# Validation for the one-time admin superuser bootstrap done by entrypoint.sh.
#
# Sourced by docker/entrypoint.sh and by docker/tests/test_superuser_env.sh.
# It must not do anything on its own when sourced, so it defines functions only.

_superuser_env_error() {
    echo "ERROR: $*" >&2
}

# check_superuser_env
#   Returns 0 when it is safe to continue and 1 (after printing why to stderr)
#   when it is not. Nothing is checked unless the bootstrap is explicitly
#   enabled with CREATE_DEFAULT_SUPERUSER=true, so the default is "do nothing".
check_superuser_env() {
    if [ "${CREATE_DEFAULT_SUPERUSER:-false}" != "true" ]; then
        return 0
    fi

    local password="${DEFAULT_SUPERUSER_PASSWORD:-}"
    local username="${DEFAULT_SUPERUSER_USERNAME:-admin}"

    if [ -z "${password}" ]; then
        _superuser_env_error "CREATE_DEFAULT_SUPERUSER=true but DEFAULT_SUPERUSER_PASSWORD is not set."
        _superuser_env_error "Set a generated secret (for example: openssl rand -hex 16) or set CREATE_DEFAULT_SUPERUSER=false."
        return 1
    fi

    if [ "${#password}" -lt 12 ]; then
        _superuser_env_error "DEFAULT_SUPERUSER_PASSWORD must be at least 12 characters."
        return 1
    fi

    local lower_password lower_username
    lower_password="$(printf '%s' "${password}" | tr '[:upper:]' '[:lower:]')"
    lower_username="$(printf '%s' "${username}" | tr '[:upper:]' '[:lower:]')"

    # Refuse the well-known defaults and placeholders this project (and its
    # .env.example history) has used, plus anything that is just the username.
    case "${lower_password}" in
        admin*|password*|changeme*|change-me*|12345*|qwerty*|newfies*)
            _superuser_env_error "DEFAULT_SUPERUSER_PASSWORD is a well-known default or placeholder. Use a generated secret."
            return 1
            ;;
    esac
    if [ "${lower_password}" = "${lower_username}" ]; then
        _superuser_env_error "DEFAULT_SUPERUSER_PASSWORD must not equal the username."
        return 1
    fi

    return 0
}
