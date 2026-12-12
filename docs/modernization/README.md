# Modernization: Python 3 and Django 5.2

## Scope and safety rules

This branch is an isolated modernization effort. The `main` branch remains the production reference and must not be changed by this work.

The goal is to preserve the existing nDialer product behavior while moving the application runtime from Python 2.7 / Django 1.7.7 to a supported Python 3 runtime and Django 5.2 LTS.

The branch currently contains compatibility inventory, CI tooling, tests, and narrowly scoped Python 2 syntax-only print conversions. It has not changed dependencies, database schema, Docker images, FreeSWITCH behavior, or application URLconf.

## Initial repository inventory

The initial inspection of the current application found:

- Approximately 359 Python source files.
- 30 legacy `south_migrations` paths alongside Django migration packages.
- Python 2-only syntax in the old test runner (`print '...'`).
- Django 1.7-era APIs including `django.conf.urls.patterns/url`, `django.core.urlresolvers`, `MIDDLEWARE_CLASSES`, `TEMPLATE_DIRS`, `TEMPLATE_CONTEXT_PROCESSORS`, `django.utils.importlib`, and `ugettext`.
- Django 1.7.7 and Python 2.7 pinned in the runtime requirements and Docker image.
- Celery 3.1 / django-celery 3.1 and Kombu 3.0, which need a deliberate Celery migration rather than a version bump.
- Django REST Framework 2.4 and multiple old Django add-ons that may be unmaintained or incompatible with Django 5.2.
- A FreeSWITCH ESL Python extension copied from the FreeSWITCH 1.4 build into the Python 2.7 site-packages directory. This native extension cannot be assumed to work with Python 3; it must be rebuilt for the selected Python ABI or replaced with a supported integration.
- The current test settings use in-memory SQLite. Production Docker settings use PostgreSQL, so passing unit tests alone do not prove PostgreSQL compatibility.
- The current Docker application image uses Python 2.7 / Debian Buster. The FreeSWITCH image is a separate build and should remain unchanged until ESL compatibility is proven.

The existing CI is a useful legacy baseline, but it installs archived Python 2 dependencies and applies compatibility workarounds. It is not a suitable target CI configuration for the modernized application.

## Current progress (2026-12-12)

- Added a read-only Python 3.12 AST inventory and a non-blocking GitHub Actions workflow.
- The first scan found Python 2 `print` statements in 11 files. These statements have been converted to Python 3 calls without intentionally changing application logic.
- The latest scan parsed all 347 Python files under `newfies/` and reported **0 syntax findings**. This verifies parse compatibility only; it does not prove runtime compatibility.
- No dependencies, Docker base images, database schema, FreeSWITCH image, or production branch were changed.
- Added a read-only Django API/dependency inventory. It found 89 `render_to_response` lines, 87 `RequestContext` lines, 72 `ugettext` import lines, 35 legacy URL `patterns()` lines, 14 `django.core.urlresolvers` import lines, and legacy settings/middleware. See [Django API and dependency inventory](django-api-inventory.md).
- The inventory identified 12 direct legacy dependency pins to review, including Django 1.7.7, Celery 3.1, django-celery 3.1, DRF 2.4, South, django-dajaxice/dajax, django-audiofield and django-bower.
- Inspected the root URLconf and discovered app URL modules. The actual root include order is API, agent API, frontend, contact, campaign, CDR, DNC, profile, survey, audio, frontend-notification, appointment and SMS. `agent/urls.py` and `callcenter/urls.py` exist but are not included. `frontend/urls.py` is already partly list-based, while most other URL modules still use `patterns()` and string-based views. See [URL routing migration inventory](url-routing-inventory.md).
- Added `scripts/modernization/dump_urlconf.py`, a Python 2.7 / Django 1.7-compatible utility that exports active leaf routes (regex, name, callback, namespaces, defaults and include order) to JSON.
- **Captured the first executable legacy URLconf baseline through GitHub Actions:** 620 active URL patterns loaded successfully under Python 2.7.18 / Django 1.7 using `newfies_dialer.settings_docker`. The artifact is retained in workflow run [#2](https://github.com/gudge25/nDialer/actions/runs/49001578982). This is a Docker-settings baseline, not yet a production-settings baseline; `DEBUG=false`, so the conditional Debug Toolbar route is absent. See [URL routing migration inventory](url-routing-inventory.md) for counts, duplicate-route observations and limitations.
- The captured snapshot contains 510 named and 110 unnamed leaves, 352 admin routes, 16 exact-regex duplicate groups and 74 duplicate route-name groups. Duplicates are audit targets, not automatically defects.
- Added `scripts/modernization/compare_urlconf.py` to compare old and new snapshots, including duplicate route multiplicity and relative route order. Added five unit tests for additions, removals, duplicate routes and ordering.
- The latest Python 3 compatibility workflow passed: **0 Python syntax findings and 7 unit tests passed** (URL snapshot traversal and comparison helpers).
- Added `scripts/modernization/check_url_contract.py` with executable `resolve()` / `reverse()` checks for representative frontend/auth, campaign/contact/CDR, appointment/audio/DNC/survey/SMS, agent queue-status and REST API routes. The legacy Python 2.7 / Django 1.7 workflow now runs this checker after exporting the URL snapshot. These are representative contract tests, not yet exhaustive coverage of all 620 routes.
- The URL contract workflow intentionally uses the legacy Docker settings with CI-only values and does not connect to production PostgreSQL/Redis. Passing it proves URL resolver compatibility in that environment, not full production behavior.
- Added a read-only Django ORM/model/migration inventory and AST scanner. A deeper South-vs-Django migration comparison found that South migration 0005 adds nullable `Subscriber.agent` while the current model comments it out; the Django initial migration contains `collected_data` and `external_link` but omits `agent`. Added read-only PostgreSQL schema/migration-history queries; no DB access or schema changes were performed. The reviewed core models use legacy relation declarations without explicit `on_delete`; generic foreign keys, South + Django migration coexistence, model signals and custom lifecycle methods require deliberate review. No deletion policy or schema was changed. See [Django ORM and migration inventory](orm-model-inventory.md).
- Added a static DRF 2.4 API migration/security inventory. It records removed serializer/request/view lifecycle APIs, explicit pagination requirements, endpoint contracts to preserve, and authorization risks in agent profile/subscriber/queue-status endpoints. A focused source pass traced these findings into the concrete views, permission class and serializers, including the unresolved `Subscriber.agent` model/serializer mismatch. A further pass documented manager API ownership filters, permission classes, bulk/subscriber import semantics, audio upload handling, appointment actions and the subscriber-per-campaign raw SQL/result mapping. No API behavior has been changed. See [DRF API migration inventory](drf-api-inventory.md). Added `scripts/modernization/check_drf_compat.py` as a read-only scanner for DRF 2-era request/serializer/view patterns; its focused unit tests and report now run in the Python 3 compatibility workflow.
- The legacy snapshot workflow emitted a dependency warning: `django-redisboard 1.2.0` declares `redis>=2.10.0`, while the legacy environment pins Redis 2.9.1. URLconf loading still succeeded; this mismatch should be tracked during dependency remediation.
- No application URLconf, runtime, dependency, database schema, Docker base image, or FreeSWITCH image has been changed. Bulk URL/API replacement remains deferred until the baseline and critical route contracts have been reviewed.

## Migration principles

1. Preserve `main`; do all work on `modernization/python3-django52`.
2. Make small, reviewable commits. Do not combine a framework migration with a FreeSWITCH upgrade.
3. Keep the existing database schema and data migration path intact until a PostgreSQL-backed migration test proves the replacement.
4. Capture critical dialer behavior before changing call-control code.
5. Do not remove legacy South migrations until their history and production database upgrade path are understood.
6. Do not claim compatibility based only on successful imports or unit tests; require PostgreSQL and FreeSWITCH integration checks.
7. Pin dependencies and avoid floating Git branches or unversioned build inputs.

## Proposed sequence

### Phase 0 — Baseline and compatibility inventory

- Record current test and CI results.
- Inventory direct and transitive dependencies.
- Identify Python 2 syntax and Python 2 runtime assumptions.
- Identify deprecated Django APIs and custom middleware/template integrations.
- Identify FreeSWITCH ESL usage and native-library boundaries.
- Identify database migrations and schema assumptions.
- Capture both Docker-settings and production-equivalent Django 1.7 URL resolver snapshots.

### Phase 1 — Python 3 compatibility

- Select the initial supported interpreter (proposed: Python 3.12).
- Convert Python 2 syntax and behavior carefully, including text/bytes boundaries, iteration, imports, and exception handling.
- Replace or upgrade dependencies that do not support Python 3.
- Rebuild or replace the ESL binding for the selected Python runtime.
- Add a repeatable test environment before moving the Django framework.

### Phase 2 — Django 1.7 to Django 5.2 LTS

- Migrate through framework/API changes in controlled steps.
- Replace removed URL, middleware, template, translation, authentication, and ORM APIs.
- Replace incompatible Django add-ons with maintained equivalents or small internal adapters.
- Upgrade Django REST Framework and API behavior with compatibility tests.
- Reconcile old South migration history with Django's migration framework without losing existing customer data.

### Phase 3 — Runtime and infrastructure

- Move the application container to a supported Python/Debian base image.
- Upgrade PostgreSQL and Redis independently, with backup/restore and data migration tests.
- Replace Celery 3 / django-celery with a supported Celery integration.
- Pin all application and image build dependencies.
- Keep FreeSWITCH upgrade work separate from the application runtime migration.

### Phase 4 — Validation and rollout

- Run unit tests and PostgreSQL integration tests.
- Run end-to-end dialer tests against a staging FreeSWITCH instance.
- Validate campaign scheduling, originate, call state handling, DTMF, recordings, CDR, agent login/logout, SMS, and scheduled jobs where enabled.
- Perform load and soak tests.
- Document backup, rollback, and production cutover procedures.

## First technical blockers to resolve

| Area | Finding | Why it matters |
|---|---|---|
| Python syntax | The initial scan found 11 files with Python 2 `print` statements; all 347 scanned files now parse under Python 3.12 | Parse compatibility is only the first gate; runtime semantics and dependency support remain unverified |
| Django URLs | `patterns`, old `url`, and `django.core.urlresolvers` | Removed from modern Django |
| Django settings | Old middleware and template settings | Must be converted to current settings contracts |
| Celery | Celery 3 / django-celery 3 integration | Needs task and scheduler migration |
| REST API | DRF 2.4 | API serializers, auth, pagination, and routing need compatibility checks; see [DRF API migration inventory](drf-api-inventory.md) for static findings and the required authorization review |
| ESL | Python 2 native extension from FreeSWITCH 1.4 | Requires a Python 3-compatible binding/integration |
| Database | SQLite test configuration vs PostgreSQL runtime | Need real PostgreSQL integration coverage |
| Migrations | Historical South migrations | Existing installations may depend on migration history |

## Definition of done

The modernization is not complete until:

- The application runs on the selected supported Python 3 version and Django 5.2 LTS.
- All maintained dependencies are pinned and install reproducibly.
- Existing production data can be upgraded without loss.
- PostgreSQL integration tests pass.
- FreeSWITCH ESL operations pass end-to-end tests.
- Critical outbound call flows and agent workflows behave as before.
- CI enforces tests and the configured quality/security gates.
- Deployment and rollback documentation is available.
