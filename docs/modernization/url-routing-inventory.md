# URL routing migration inventory

Inspected on 2026-12-12 from the modernization branch. This document records the current routing structure before any URLconf rewrite. It is not a proposed new URL design and does not change application behavior.

## Root URLconf

The root URLconf is `newfies/newfies_dialer/urls.py` (`ROOT_URLCONF = 'newfies_dialer.urls'`).

The actual source order in `newfies/newfies_dialer/urls.py` is:

1. Direct root routes: logout, admin, i18n, JavaScript catalog, admin-tools, static serving, configured Dajaxice endpoint, and accounts.
2. Debug Toolbar route `^__debug__/`, conditional on `settings.DEBUG`.
3. Imported URL lists appended in this exact order: API, agent API, frontend, dialer contact, campaign, CDR, DNC, user profile, survey, audio, frontend notifications, appointment, then SMS.
4. Final media-serving regex built from `settings.MEDIA_URL`.

**Important correction:** appointment routes are appended after frontend notifications, not near the start of the imported URL list. The executable resolver snapshot confirms this ordering. The earlier order recorded in this inventory was incorrect.

The accounts include mounts four explicit auth routes (login, logout, password change, password-change-done), then includes `registration.backends.default.urls`. Do not simplify this block without checking the registration package's actual URL set and the project's self-registration/password-reset security policy.

The root URLconf still uses `patterns()`, legacy string-based view references, `django.core.urlresolvers.reverse_lazy`, and legacy static-serving imports. The Dajaxice route is generated from `dajaxice_config.dajaxice_url`, so it is not a fixed literal prefix.

## Imported URL modules

| Module | Current form / notes |
|---|---|
| `newfies/frontend/urls.py` | Already uses a Python list and callable views with `url()`; includes index, login, logout, dashboard and related frontend paths. |
| `newfies/apirest/urls.py` | Uses `patterns()`; custom REST endpoints plus a DRF router under `^rest-api/`, and browsable API auth under `^api-auth/`. |
| `newfies/agent/api_urls.py` | Uses `patterns()`; agent router, browsable API auth, queue-status endpoint and token-auth endpoint. |
| `newfies/appointment/urls.py` | Uses `patterns()` and string-based view names; named calendar, calendar-user, calendar-setting, event and alarm routes. Appended after frontend notifications in the root URLconf. |
| `newfies/dialer_contact/urls.py` | Uses `patterns()` and string-based view names; phonebook/contact routes. |
| `newfies/dialer_campaign/urls.py` | Uses `patterns()` and string-based view names; campaign routes. |
| `newfies/dialer_cdr/urls.py` | Uses `patterns()` and string-based view names; call-report routes. |
| `newfies/dialer_audio/urls.py` | Uses `patterns()` and string-based view names; audio routes. |
| `newfies/dnc/urls.py` | Uses `patterns()` and string-based view names; DNC routes. |
| `newfies/survey/urls.py` | Uses `patterns()` and string-based view names; survey routes. |
| `newfies/user_profile/urls.py` | Uses `patterns()` and string-based view names; user profile route. |
| `newfies/mod_sms/urls.py` | Uses `patterns()` and string-based view names; SMS routes. |
| `newfies/dialer_gateway/urls.py` | Defines an empty `patterns()` list. |
| `newfies/dialer_settings/urls.py` | Defines an empty `patterns()` list. |
| `newfies/agent/urls.py` | Exists but is not imported by the root URLconf (the import is commented out). |
| `newfies/callcenter/urls.py` | Exists but is not imported by the root URLconf (the import is commented out). |

The root URLconf imports `frontend_notification.urls`; the executable snapshot confirms that it contributes active routes, including the `user_notification/` endpoints.

## Resolver snapshot utility and captured baseline

Added `scripts/modernization/dump_urlconf.py`. It is compatible with Python 2.7 / Django 1.7 and records each active leaf route's combined regex, name, callback, namespace/app-name chain, default arguments and include-order index.

The `Legacy URLconf Snapshot` GitHub Actions workflow successfully executed the real Django 1.7 URLconf in a Python 2.7.18 container and uploaded a JSON artifact. Run #2 captured **620 active URL patterns** from root URLconf `newfies_dialer.urls`, using `newfies_dialer.settings_docker`. The artifact is named `legacy-urlconf-before-23e34daefcbfef8402605089f64789b13dfaba73` and is retained in GitHub Actions for 30 days.

Important scope limitation: this is a successful executable Docker-settings baseline, not yet a production-settings baseline. The workflow reproduces the Docker image's settings-module layout and uses CI-only environment values; it does not connect to production PostgreSQL or Redis. `DEBUG` is false in this run, so the conditional Debug Toolbar route is not present in the 620-route snapshot. Re-run with the exact production-equivalent settings before treating this as the final deployment contract.

The captured snapshot has 510 named and 110 unnamed leaves, 194 distinct callback labels, and 352 admin routes. It contains 16 exact-regex duplicate groups (32 routes involved), including the root logout route and duplicate admin registrations. It also contains 74 duplicated route-name groups (155 routes involved); many are expected from DRF format-suffix routes or shared router names across API prefixes. These are audit targets, not automatic defects. Preserve order and behavior until each group is understood.

Run manually from the repository root in the legacy application environment:

```sh
PYTHONPATH=newfies \
DJANGO_SETTINGS_MODULE=newfies_dialer.settings \
python scripts/modernization/dump_urlconf.py --output /tmp/urlconf-before.json
```

The traversal helper has unit tests using fake resolver objects. These validate regex joining, nested include ordering, namespaces, callbacks and inherited defaults without importing Django. The branch compatibility workflow runs them under Python 3.12. This validates the traversal algorithm; the separate legacy snapshot workflow validates that the actual Django 1.7 URLconf loads under the Docker settings module.

## Existing test/CI baseline

- `.github/workflows/build.yml` runs the legacy application test suite in a Python 2.7 container and sets `DJANGO_SETTINGS_MODULE=newfies_dialer.settings_test`.
- The workflow installs legacy dependencies and starts Redis inside the job container before running `pytest newfies/ -v -s`.
- `.travis.yml` is also Python 2.7 / Django 1.7-era configuration and runs only the appointment test module.
- Added `scripts/modernization/check_url_contract.py`, an executable Python 2.7 / Django 1.7 contract check run in the legacy snapshot workflow. It asserts resolution of frontend/auth and registration, campaign/contact/CDR, appointment/audio/DNC/survey/SMS, representative REST router list/detail endpoints, agent router/authentication and agent queue-status paths; it also asserts reverse paths for stable named routes. It deliberately avoids asserting view implementation details. The suite currently has 10 test methods and exercises 35+ representative path cases.
- The contract check covers representative routes, not every one of the 620 leaves. It does not yet verify every namespace, duplicate-name reverse behavior across the complete router set, dynamic Dajaxice prefixes, all admin routes, or production-only DEBUG routes.
- Test settings have historically used SQLite. A route test can run on SQLite, but API/database behavior still needs separate PostgreSQL validation.

## Migration hazards

- Preserve include order: earlier regexes can shadow later, more specific routes.
- Preserve regex behavior, including trailing slashes, capture group names, accepted ID formats, and greedy `(.+)` patterns.
- Preserve route names and duplicate names exactly until callers/templates are audited. Several API routes deliberately reuse a name for multiple parameterized patterns.
- Preserve router prefixes, basename behavior, and browsable API authentication paths.
- Keep the disabled `agent/urls.py` and `callcenter/urls.py` disabled unless activation is explicitly intended and separately reviewed.
- Preserve dynamic Dajaxice URL configuration and conditional Debug Toolbar behavior.
- Review static/media serving separately; do not casually carry development-serving patterns into production.
- Verify auth/registration endpoints and password-reset behavior before replacing the accounts include.

## Safe migration procedure

1. Capture both Docker-settings and production-equivalent Django 1.7 resolver snapshots.
2. Extend `scripts/modernization/check_url_contract.py` with route cases from the captured JSON baseline, including representative numeric and non-numeric captures, namespaces, and intentional duplicate-name behavior. Keep the executable snapshot as the authoritative source when adding cases.
3. Convert URL modules in bounded groups, replacing string views with callables and `patterns()/url()` with `path()/re_path()` as appropriate.
4. Compare old and new resolver snapshots. Any route addition, removal, precedence change, name change or capture change must be explained.
5. Run the existing application tests, then PostgreSQL-backed API and dialer integration tests.

No application URLconf files were modified in this contract-test step; only a standalone checker and CI invocation were added.
