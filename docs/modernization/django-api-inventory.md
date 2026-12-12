# Django API and dependency inventory

Generated from the read-only scanner on 2026-12-12. This is a source-text inventory, not a complete semantic compatibility assessment. Counts are matching source lines, not necessarily unique call sites or files.

## Scanner result

- Python source files scanned: 347.
- Workflow: [Python 3 compatibility inventory](https://github.com/gudge25/nDialer/actions/runs/48999842396).
- Workflow conclusion: success. The scanner is informational and does not run the Django application.

| Pattern | Matching lines | Migration implication |
|---|---:|---|
| `urlpatterns = patterns(...)` / import of `patterns` | 35 | Rewrite URLconfs to list-based `path()` / `re_path()`; preserve regexes, names, namespaces and include ordering. |
| `django.core.urlresolvers` | 14 | Move reverse/resolve imports to `django.urls`. |
| `django.conf.urls.url` import | 4 | Replace with `re_path()` where regex semantics are required. |
| `render_to_response()` | 89 | Replace with `render()` after checking context and response behavior. |
| `RequestContext()` | 87 | Remove explicit wrapper only after matching template context processor behavior. |
| `ugettext` / `ugettext_lazy` | 72 | Replace with `gettext` / `gettext_lazy`; review lazy translation and pluralization. |
| Legacy `django.core.context_processors` paths | 13 | Map to `django.template.context_processors`; verify media/static processors that were removed. |
| `MIDDLEWARE_CLASSES` | 3 | Convert to `MIDDLEWARE`; inspect ordering and middleware removed or changed in Django 2+. |
| `TEMPLATE_DIRS` | 2 | Move directories into `TEMPLATES[...]['DIRS']`. |
| `TEMPLATE_CONTEXT_PROCESSORS` | 2 | Move into `TEMPLATES[...]['OPTIONS']['context_processors']`. |
| `force_unicode` | 2 | Replace with `force_str` after reviewing byte/text assumptions. |
| `SessionAuthenticationMiddleware` | 1 | Remove; Django no longer provides this middleware. |
| `AUTH_PROFILE_MODULE` | 1 | Replace the removed profile mechanism with explicit user/profile relations and update call sites. |
| `ADMIN_MEDIA_PREFIX` | 1 | Remove; use staticfiles/admin defaults. |

## Direct legacy dependency pins found

| Requirement | Current pin | Initial assessment |
|---|---|---|
| Django | 1.7.7 | Core framework; direct migration required. |
| Celery | 3.1.17 | Replace with supported Celery; audit task names, routing, retries, beat and result backend. |
| django-celery | 3.1.16 | Remove in favor of modern Celery Django integration/configuration. |
| Kombu | 3.0.24 | Upgrade with Celery as a coordinated set. |
| Django REST Framework | 2.4.4 | API migration required; capture serializers, authentication, permissions, pagination and router behavior. |
| South | 1.0.2 | Do not remove until production migration history is mapped and tested. |
| redis | 2.9.1 | Upgrade client with Redis server compatibility tests. |
| django-redis-cache | 0.13.0 | Replace with a maintained Django Redis cache backend. |
| django-dajaxice-ng | 0.6.0.0 | Legacy AJAX transport; identify all browser endpoints and replace or isolate. |
| django-dajax-ng | 0.9.4 | Legacy AJAX framework; identify all dajax decorators and client-side usage. |
| django-audiofield | 0.6.6 | Review upload, waveform/player, storage and middleware behavior; likely needs replacement. |
| django-bower | 5.0.2 | Replace with built static assets; Bower is legacy. |
| psycopg2 | 2.6 | Replace with a maintained PostgreSQL driver and test against production PostgreSQL. |

## Migration order and guardrails

1. **Capture behavior before framework edits.** Add tests for login/session behavior, tenant/profile lookup, campaign CRUD, API auth/pagination, audio upload/playback, scheduled tasks and call originate.
2. **Resolve URL routing as a dedicated change.** Preserve URL names and regex semantics; compare the old and new route resolver results.
3. **Migrate settings and middleware.** Keep middleware order explicit and test CSRF, sessions, locale, CORS, pagination and audio thread-local behavior.
4. **Replace template response APIs.** Convert in bounded batches and compare rendered context and response status/headers.
5. **Replace REST Framework and AJAX dependencies.** Treat these as API behavior changes; do not assume serializer/router compatibility.
6. **Migrate Celery and Redis separately from Django routing.** Preserve queue names (`default`, `sms_tasks`, `appointment`), routing keys and scheduled task cadence.
7. **Preserve PostgreSQL data and South history.** Prove the upgrade on a production-like copy before changing migration metadata.
8. **Keep FreeSWITCH ESL isolated.** No Python runtime switch is complete until the native ESL module is rebuilt for the chosen Python ABI and originate/event flows pass staging tests.

## Important limitations

- Scanner counts are line matches and may include patterns in string literals or configuration values; manual review is required.
- The scanner does not inspect third-party package internals or prove that a pinned release supports Python 3 / Django 5.2.
- The current test setup uses SQLite and does not prove PostgreSQL behavior.
- No application runtime, dependency, database schema, Docker base image or FreeSWITCH image was changed as part of this inventory.
