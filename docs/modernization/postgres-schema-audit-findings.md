# PostgreSQL schema audit findings

Audit run: [PostgreSQL Schema Audit #3](https://github.com/gudge25/nDialer/actions/runs/49007836150)  
Audited commit: `a504453015eecbf3c99ff4e95a505fbad981f8c6`  
Database: ephemeral PostgreSQL 9.6.24, created from the repository's Django migrations and bootstrap fixtures.

## What this run proves

- The legacy Python 2.7 application can apply its checked-in Django migrations to PostgreSQL 9.6.
- The three Docker bootstrap fixtures load successfully.
- The read-only SQL inventory completed successfully after fixing the CI `PGPASSWORD` handling and making SQL errors fail the step.
- The inventory returned 96 foreign-key constraints and 189 columns across the selected core tables.
- In this freshly migrated schema, all 96 foreign keys are `NO ACTION`, validated, and `DEFERRABLE INITIALLY DEFERRED`.
- `django_migrations` exists and records seven selected app migrations. `south_migrationhistory` does not exist in this fresh database.
- `dialer_subscriber.agent_id` is absent from this fresh schema.

## Subscriber.agent migration discrepancy

The checked-in history is inconsistent by design or by migration consolidation; production state cannot be inferred from this CI database:

1. South migration `dialer_campaign/south_migrations/0005_auto__add_field_subscriber_collected_data__add_field_subscriber_agent_.py` adds three fields: `Subscriber.collected_data`, `Subscriber.agent` (nullable FK to `auth.User`), and `Campaign.external_link`.
2. Django migration `dialer_campaign/migrations/0001_initial.py` already includes `collected_data` and `external_link`, but does not include `Subscriber.agent`.
3. Current `Subscriber` model keeps the `agent` field commented out.
4. A source search did not find `subscriber__agent` lookups. Remaining `agent_id` occurrences are in agent-related APIs/admin/filtering, campaign UI filters, simulator code, or historical migration files; they must not automatically be interpreted as use of `Subscriber.agent`.

**Decision:** do not reintroduce `Subscriber.agent` or add/drop its database column until a sanitized production schema and migration-history comparison establishes whether it exists and whether it contains meaningful values.

## Foreign-key deletion semantics

The PostgreSQL `NO ACTION` constraint action is not proof of the Django ORM's deletion behavior. Django's `on_delete` handling is primarily ORM-level; the legacy model declarations generally omit explicit `on_delete`, and the static scanner reports 76 relation declarations requiring review (including relation types that do not take `on_delete`). Do not mechanically add `CASCADE` or infer intended behavior from the SQL constraint action alone.

Before the Django 5.2 model conversion:

- map each actual `ForeignKey` / `OneToOneField` to its legacy ORM behavior and historical migration state;
- exclude `ManyToManyField` from `on_delete` work;
- compare FK columns, nullability, indexes, constraints, and migration history against a sanitized production schema;
- add deletion-behavior tests for campaign, subscriber, contact, callrequest, gateway, CDR, and agent-related records.

## Corrected source-level ORM relation inventory

A second pass over the active declarations in the 15 tracked `newfies/*/models.py` files corrected the earlier static-scan count. The current source contains:

- 62 `ForeignKey` declarations;
- 2 `OneToOneField` declarations;
- 3 `ManyToManyField` declarations;
- 67 relation declarations in total, of which 64 are FK/O2O fields relevant to explicit `on_delete` handling.

The three active M2M declarations are `Campaign.phonebook`, `SMSCampaign.phonebook`, and `UserProfile.userprofile_gateway`. They do not take `on_delete`. The two O2O declarations are `Profile_abstract.user` and `SMSMessage.message`.

The earlier figure of 76 was an overcount from the first static pass and must not be used as the migration scope. This inventory is limited to direct declarations in the tracked application model files; it does not claim to include inherited or third-party model fields, dynamically constructed fields, or every model installed from dependencies.

### Legacy default confirmed

The pinned legacy dependency is Django 1.7.7 (`requirements/basic.txt`). In the Django 1.7.7 source, `ForeignKey.__init__()` uses `kwargs.pop('on_delete', CASCADE)` when constructing its relation. `OneToOneField` inherits the FK behavior. Therefore, for these declarations that omit `on_delete`, the legacy ORM default is `CASCADE`.

For the Django 5.2 conversion, explicitly specifying `on_delete=models.CASCADE` is the compatibility-preserving default for the 64 FK/O2O declarations, subject to regression tests and production-schema comparison. This does **not** justify changing SQL FK actions or deleting records through raw SQL; ORM collector behavior and database constraint actions remain separate concerns.

Reference: Django 1.7.7 source, `django/db/models/fields/related.py` — `ForeignKey.__init__()`: https://github.com/django/django/blob/1.7.7/django/db/models/fields/related.py

## Historical Django migration compatibility blocker

The checked-in initial Django migrations also serialize legacy relation fields without an explicit `on_delete`. A focused audit of eight initial migration files found 57 such declarations:

| Migration | FK/O2O declarations missing `on_delete` |
|---|---:|
| `dialer_campaign/migrations/0001_initial.py` | 8 |
| `dialer_cdr/migrations/0001_initial.py` | 10 |
| `dialer_contact/migrations/0001_initial.py` | 2 |
| `calendar_settings/migrations/0001_initial.py` | 5 |
| `mod_sms/migrations/0001_initial.py` | 8 |
| `survey/migrations/0001_initial.py` | 17 |
| `user_profile/migrations/0001_initial.py` | 5 |
| `dnc/migrations/0001_initial.py` | 2 |
| **Total** | **57** |

Django 1.7.7 serialized these fields without the argument because its FK default was `CASCADE`. Django 5.2 requires the argument when constructing a `ForeignKey` / `OneToOneField`; consequently, importing these historical migration modules under Django 5.2 is expected to raise a `TypeError` before migration planning can complete.

**Migration strategy to validate (not yet applied):** add explicit `on_delete=models.CASCADE` to the affected historical migration field definitions, preserving the legacy default. Before changing migration history, test this against (1) a clean PostgreSQL database applying the full graph and (2) a sanitized database copy whose existing migration records match a long-lived installation. Also scan third-party migrations and all remaining app migration files; this focused count is not yet a complete repository-wide migration inventory. Do not squash or regenerate migration history as part of this compatibility fix.

## Scope limitation and next evidence needed

This audit is a clean CI database, not a restored production database. It contains fixture data only; the reported absence of `agent_id` and South history says nothing definitive about a long-lived installation.

The next reliable step is to run the same read-only SQL inventory against a sanitized production/staging schema copy, with PII and secrets removed. No production credentials or live database access are needed for that comparison.
