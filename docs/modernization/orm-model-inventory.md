# Django ORM, model and migration inventory

## Scope and method

This is a static source review of the legacy model layer on `modernization/python3-django52`. It covers the core dialer entities, agent/call-center entities, surveys, DNC, SMS and appointment models, plus the checked-in migration history. It does not inspect a live PostgreSQL database or production data.

A read-only AST scanner, `scripts/modernization/check_model_compat.py`, inventories relation declarations, missing explicit `on_delete`, generic relations, signal registrations, transaction usage and model lifecycle overrides. It excludes migration directories from model-field counts so historical migration operations are not mistaken for current model declarations.

## Findings requiring review

### 1. Foreign-key deletion behavior is implicit

The reviewed model declarations use Django 1.7-style `ForeignKey` and `OneToOneField` declarations without explicit `on_delete`. This includes important ownership and dialer relationships:

- `Campaign`: owner User, A-leg Gateway, optional SMS Gateway, ContentType, optional DNC and voicemail AudioFile.
- `Subscriber`: Contact and Campaign.
- `Phonebook` / `Contact`: User ownership and Phonebook membership.
- `Callrequest`: User, Subscriber, Campaign, Gateway, ContentType and self-referential parent call.
- `VoIPCall`: User, Gateway, Callrequest and dialcode.
- `AgentProfile`: manager; `CallAgent`, `Queue` and `Tier`: agent, manager, queue and callrequest.
- Survey templates, surveys, sections, branching, results and aggregates.
- Appointment Event, Occurrence, Alarm, AlarmRequest, Calendar and Rule relationships.
- SMS campaign, SMS subscriber and SMS message relationships.
- Gateway's self-referential failover relation.

Django 2+ requires explicit `on_delete` for relational fields. Do not mechanically add `CASCADE`: deleting a User, Campaign, Contact, Gateway, Survey, Event or Callrequest may have very different business consequences. In particular, call history, recordings/CDRs, campaign subscribers, survey results and appointment history may need retention rather than cascading deletion.

**Required next step:** map each relation to intended deletion semantics using historical South migrations, generated Django migrations, actual PostgreSQL foreign-key constraints, and representative production data. Record the approved policy per relation before changing model declarations.

### 2. Generic foreign keys

`Campaign` and `Callrequest` each use `ContentType` + `object_id` + legacy `django.contrib.contenttypes.generic.GenericForeignKey`. This API moved in modern Django to `django.contrib.contenttypes.fields.GenericForeignKey`. Generic relations do not create a normal database FK to the target object, so target deletion and orphan cleanup need explicit policy and tests.

### 3. Mixed migration history

Several apps contain both modern Django migration packages and legacy `south_migrations`. The checked paths include:

- `dialer_campaign`: Django `0001_initial`, `0002_campaign_stoppeddate`; six South migrations.
- `dialer_contact`: Django `0001_initial`; four South migrations.
- `dialer_cdr`: Django `0001_initial`; two South migrations.
- `mod_sms`: Django `0001_initial`, `0002_smscampaign_stoppeddate`.

The checked-in initial Django migrations serialize the old relation declarations without `on_delete`, consistent with the legacy model era. Do not delete South history or regenerate initial migrations until the production database's `django_migrations` / South migration records and schema have been inspected. A fresh install and an upgraded customer database may have different histories.

### 4. Signals and lifecycle side effects

The source review found model signal hooks in the agent, call-center, campaign, SMS and survey areas, plus the appointment `pre_save` handler. These hooks update related state or trigger side effects; they must be preserved and tested through create, update, delete and bulk-operation paths.

Some hooks call shared synchronization logic for call-center Queue/Tier changes. A modernization must verify whether `QuerySet.update()`, bulk operations, cascades or transaction rollbacks bypass or reorder expected side effects.

### 5. Transactions and data consistency

The campaign model contains a `transaction.atomic` operation. The current review did not establish that bulk subscriber/contact imports and related campaign operations are consistently atomic. This is a separate behavior question; do not broaden transaction boundaries without checking partial-import behavior and lock/rollback expectations.

### 6. Model API compatibility

The source contains legacy `__unicode__` methods and custom `save()` implementations on user proxy models and Agent. These need conversion/validation for Python 3 and Django 5.2. The custom save methods accept only `**kwargs` rather than the conventional `*args, **kwargs`; callers and superclass behavior should be checked before modifying them.

## Validation plan before ORM changes

1. Obtain a schema-only PostgreSQL dump from a representative production database, including FK constraints, indexes, unique constraints and nullability.
2. Record installed migration state for Django and South on each deployed environment.
3. Compare live FK constraints with the model declarations and both migration histories.
4. Decide retention/cascade/protect/set-null semantics for every relation, prioritizing campaign ownership, subscriber/call history, survey results, agent/queue membership and appointments.
5. Add PostgreSQL integration tests for each approved deletion policy, including self-referential and generic relations.
6. Verify signal behavior, transaction rollback, task dispatch and synchronization side effects.
7. Only then author forward-only migration steps; rehearse upgrade and rollback against a restored production-like database.

## Scanner limitations

The scanner is static and intentionally read-only. It does not resolve imported model aliases or infer intended delete semantics, inspect database constraints, execute migrations, or prove that every dynamic model declaration was found. A missing explicit `on_delete` is a compatibility work item, not a recommended value.


## Migration reconciliation findings (source-level)

A focused comparison of the campaign model, South history and Django initial migration found a concrete discrepancy:

- South `dialer_campaign` migration `0005_auto__add_field_subscriber_collected_data__add_field_subscriber_agent_` adds `dialer_subscriber.collected_data`, `dialer_subscriber.agent_id` (nullable FK to `auth.User`) and `dialer_campaign.external_link`.
- Current `Subscriber` model contains `collected_data`, but its `agent` FK is commented out.
- Current `Campaign` model contains `external_link`.
- Django `dialer_campaign.0001_initial` already serializes both `collected_data` and `external_link`, while it does not include `Subscriber.agent`.

This means the checked-in Django migration baseline has absorbed at least some schema state that was introduced incrementally in the South era, but does not represent the historical `Subscriber.agent` column. The live database may still contain that column and FK, may have had it removed manually or by an untracked migration, or may differ by deployment. Do not infer the live state from the source tree.

**Compatibility risk:** agent API serializers/views previously referred to `Subscriber.agent`, while the model field is commented out. The migration discrepancy is consistent with that unresolved code/model contract, but does not prove whether production still relies on the column.

### Required reconciliation before ORM migration

1. Run the read-only queries in [postgres-schema-audit.sql](postgres-schema-audit.sql) against a restored production-like database using a read-only account.
2. Confirm whether `dialer_subscriber.agent_id` exists, whether it has a PostgreSQL FK, its delete action, and whether values are populated.
3. Compare `django_migrations` and `south_migrationhistory` records. The presence/absence of a history table is not proof of which migration tool last modified the schema.
4. Compare the live columns and constraints with `dialer_campaign/models.py`, South migrations 0001–0006 and Django migrations 0001–0002.
5. If the column exists, inspect null/non-null counts and distinct agent IDs before deciding whether to restore the model field, preserve it as legacy data, or plan a separately reviewed removal. Do not drop or rename it during the framework upgrade.
6. Reconcile all deployed environments; staging and production may have different South/Django histories.

The SQL file is intentionally read-only. Query 5 should be run only if query 3 confirms that `south_migrationhistory` exists; migration table naming can be customized.

