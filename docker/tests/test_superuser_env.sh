#!/bin/bash
# Tests for docker/superuser_env.sh. Run from anywhere:  bash docker/tests/test_superuser_env.sh
# Needs only bash; no Docker, Django or database.
set -u

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=docker/superuser_env.sh
. "${HERE}/../superuser_env.sh"

pass=0
fail=0

# run_case <expected: ok|fail> <description> [VAR=value ...]
# Each case runs in a clean subshell with only the given variables set.
run_case() {
    local expected="$1" desc="$2"
    shift 2
    local out status
    out="$(env -i PATH="${PATH}" "$@" bash -c ". '${HERE}/../superuser_env.sh'; check_superuser_env" 2>&1)"
    status=$?
    if [ "${expected}" = "ok" ] && [ "${status}" -eq 0 ]; then
        pass=$((pass + 1)); echo "ok   - ${desc}"
    elif [ "${expected}" = "fail" ] && [ "${status}" -ne 0 ] && [ -n "${out}" ]; then
        pass=$((pass + 1)); echo "ok   - ${desc}"
    else
        fail=$((fail + 1)); echo "FAIL - ${desc} (expected ${expected}, exit ${status}, output: ${out})"
    fi
}

STRONG="3f9a1c7e5b2d4a60918e7c3b5d2f4a61"

# Bootstrap is off unless explicitly enabled - nothing is validated.
run_case ok   "no variables at all (bootstrap off by default)"
run_case ok   "explicitly disabled, even with a weak password" CREATE_DEFAULT_SUPERUSER=false DEFAULT_SUPERUSER_PASSWORD=admin123
run_case ok   "only an unrelated value of CREATE_DEFAULT_SUPERUSER" CREATE_DEFAULT_SUPERUSER=yes DEFAULT_SUPERUSER_PASSWORD=

# Enabled: missing or weak credentials must be refused.
run_case fail "enabled with no password variable"          CREATE_DEFAULT_SUPERUSER=true
run_case fail "enabled with an empty password"             CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_PASSWORD=
run_case fail "enabled with the old default admin123"      CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_PASSWORD=admin123
run_case fail "enabled with a long admin-prefixed password" CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_PASSWORD=Admin1234567890
run_case fail "enabled with the .env.example-style placeholder" CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_PASSWORD=change-me-to-something
run_case fail "enabled with a too-short password"          CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_PASSWORD=Sh0rt-pw
run_case fail "enabled with password equal to username"    CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_USERNAME=opsadmin12345 DEFAULT_SUPERUSER_PASSWORD=OpsAdmin12345

# Enabled with a real secret: allowed.
run_case ok   "enabled with a generated 32-char secret"    CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_PASSWORD="${STRONG}"
run_case ok   "enabled with a custom username and secret"  CREATE_DEFAULT_SUPERUSER=true DEFAULT_SUPERUSER_USERNAME=ops DEFAULT_SUPERUSER_PASSWORD="${STRONG}"

# The entrypoint and example env must not reintroduce the public default.
if grep -rn "admin123" "${HERE}/../entrypoint.sh" "${HERE}/../../.env.example" >/dev/null 2>&1; then
    fail=$((fail + 1)); echo "FAIL - 'admin123' is still present in entrypoint.sh or .env.example"
else
    pass=$((pass + 1)); echo "ok   - no hard-coded admin123 in entrypoint.sh or .env.example"
fi

echo
echo "${pass} passed, ${fail} failed"
[ "${fail}" -eq 0 ]
