# Django REST Framework API inventory

## Scope and baseline

This inventory describes the current legacy API implementation on the modernization/python3-django52 branch. The application currently pins Django REST Framework 2.4.4 and Django 1.7.7. This is a static source audit; no endpoint behavior has been changed and no DRF 3 runtime has been installed.

The API surface is split between:

- newfies/apirest/urls.py: manager/admin-facing REST API, including router-backed resources and several explicit legacy endpoints.
- newfies/agent/api_urls.py: agent profile, password, subscriber, queue-status and token-login endpoints.
- newfies/apirest/api_appointment/: calendar, event, alarm and related resources.

The manager router registers users, campaigns, SMS campaigns, audio files, DNC, gateways, phonebooks, contacts, subscribers, call requests, surveys/templates, mail/SMS templates and appointment resources. The agent router registers agent profiles, agent passwords and agent subscribers. Several router registrations are commented out; do not activate them as part of the migration without an explicit product decision.

## High-risk compatibility breaks

The following legacy DRF 2 APIs must be migrated deliberately before a DRF 3 deployment:

| Legacy pattern | Current locations / examples | DRF 3 migration target |
|---|---|---|
| request.DATA | agent/api_views.py, apirest/view_audiofile.py, view_subscriber.py, view_bulk_contact.py, appointment API views | request.data |
| serializer.object | agent/api_views.py token login | Use validated_data for validated input; use the instance returned by serializer.save() for saved objects |
| serializer.init_data | contact_serializers.py, dnc_contact_serializers.py, sms_campaign_serializers.py, campaign_serializers.py | initial_data, with validation and normalization moved into supported serializer hooks |
| from_native() / to_native() | agent/serializers.py: PasswordField | to_internal_value() / to_representation(); redesign the password field without relying on parent.object |
| serializers.Field | Legacy serializers including call request, phonebook, DNC, gateway and agent-profile serializers | Explicit read-only or related fields, e.g. ReadOnlyField or a deliberate related-field serializer |
| ModelSerializer Meta.model without Meta.fields | Many serializers in apirest/ and apirest/api_appointment/ | Declare an explicit field allow-list (or a reviewed __all__); do not mechanically expose every model field |
| pre_save(self, obj) | Campaign, phonebook, DNC, call request, SMS campaign, survey template, queue/tier and appointment viewsets | Move ownership assignment to perform_create() / perform_update() or serializer create/update logic |
| @action(methods=['GET']) without detail | api_appointment/view_event.py, view_alarm_request.py | Set explicit detail=True/False, use lower-case HTTP methods, and preserve existing route names/paths |
| Legacy serializer internals in get_fields(self, *args, **kwargs) | Contact, campaign, DNC-contact, SMS-campaign and appointment serializers | Port to the DRF 3 get_fields(self) contract and avoid mutating input data during field construction |

A compatibility shim is not a suitable long-term solution for these APIs: several changes alter validation, serialization, routing or save lifecycle semantics.

## Configuration and response-contract risks

The current REST_FRAMEWORK settings in newfies/newfies_dialer/settings.py specify:

- PAGINATE_BY = 10
- default authentication: Session, Basic and Token
- default permission: IsAuthenticated

DRF 3 requires explicit pagination configuration to retain the old paginated response contract. Define and test the intended pagination class and page size (normally PageNumberPagination with PAGE_SIZE = 10) rather than assuming the old PAGINATE_BY setting still applies.

The global defaults are important when reading the view code: a class attribute named authentication is not DRF's authentication_classes, and permissions is not permission_classes. In many manager API views these misspellings are masked by global defaults, but they do not enforce the per-view policy the code appears to declare. In particular:

- Most manager viewsets declare authentication = (...) instead of authentication_classes = (...). The current global authentication list happens to contain Session, Basic and Token authentication, but this coincidence must be made explicit in the migrated views and tests.
- AgentProfileViewSet, AgentSubscriberViewSet and AgentQueueStatusViewSet use permissions = (...) rather than permission_classes. They therefore fall back to the global IsAuthenticated policy, not the intended class-level policy.
- AgentProfileViewSet and AgentSubscriberViewSet do not scope their querysets to the authenticated agent. The profile viewset's queryset includes all non-staff/non-superuser agents; the subscriber viewset starts from all subscribers.
- AgentQueueStatusViewSet.get() accepts an arbitrary agent_id and returns campaign and contact details for the latest call. Its effective global permission is only IsAuthenticated; there is no visible check that the caller is the requested agent or an authorized supervisor. Treat this as a security review blocker, not just a framework migration task.
- UserViewSet exposes a read-only list of all users, including email and group membership, to any authenticated user. Confirm whether this is an intentional authenticated API contract.

These are source-level findings, not proof that every endpoint is currently exploitable in production: middleware, deployment-level restrictions and real account permissions still need verification. Do not silently preserve the apparent behavior; agree the intended authorization matrix first.

## Dialer and integration behavior to preserve

- Agent token login both authenticates the user, creates/reuses a DRF token and establishes a Django session. Preserve all three behaviors only if they are still required by the agent UI/client.
- The agent queue-status response includes subscriber ID, request UUID, campaign script/disposition metadata and contact PII. Keep the payload shape stable for the agent client, but enforce agent ownership/manager authorization.
- Subscriber creation is a compound operation: creates a contact, finds matching campaigns and creates pending subscribers while suppressing duplicate subscriber exceptions. This must remain transactionally safe and must not accidentally create duplicate dialer jobs.
- Campaign, phonebook, DNC, call request, SMS campaign and appointment resources assign ownership in legacy pre_save hooks. Moving this logic must not allow a client to submit another user's owner/manager field.
- Audio-file create/update bypasses the normal serializer save flow and uses DialerAudioFileForm, file uploads and conversion settings. Preserve upload parsing, file handling, conversion and response shape.
- Appointment custom actions update event state and return nested child/alarm data. Their HTTP methods, detail routes, response bodies and permission checks need explicit tests.
- The root API exposes browsable API login routes and token login. Keep authentication UX and token URL contracts stable unless intentionally versioned.

## Recommended migration order

1. Capture contracts first: record request/response fixtures and status codes for each active endpoint, including list pagination, hyperlinks, validation errors, file uploads, token login and appointment custom actions.
2. Resolve authorization policy: define manager, superuser, agent and appointment-user access for every resource. Specifically decide who may read/update agent profiles, subscribers, user records and another agent's queue status.
3. Port serializer contracts: explicit fields, related fields, password masking/hashing, initial_data, validation, nested/URL fields and create/update behavior. Review field allow-lists as a security boundary.
4. Port view lifecycle: request.data, perform_create/update, custom actions and custom APIViews. Keep ownership assignment server-side.
5. Restore pagination and authentication explicitly: do not rely on defaults that happen to match the old runtime.
6. Run API regression tests against PostgreSQL: test manager and agent roles, object isolation, unauthorized access, upload paths, call-request creation and appointment actions.
7. Only then upgrade DRF in the application runtime. Keep the FreeSWITCH ESL/native extension work and the Django/DRF upgrade as separate deployable changes.

## Required test matrix

At minimum, tests should cover:

- Anonymous, authenticated manager, superuser and agent access for each router resource.
- Cross-tenant reads and writes for campaigns, contacts, phonebooks, DNC, call requests, SMS and audio.
- Agent A attempting to read or mutate Agent B's profile, subscriber or queue-status data.
- Password field masking, empty-password update, placeholder-password update and actual password change.
- Token login: invalid credentials, inactive user, non-agent user, existing token and new token; session cookie behavior.
- List pagination defaults, page boundaries, ordering and stable JSON keys.
- Multipart audio upload, invalid upload, update, conversion settings and file ownership.
- Subscriber compound creation, duplicate handling, campaign matching and transaction rollback.
- Appointment custom actions, route shape, allowed methods and role restrictions.

## Audit limitations

This is a static source review based on the branch files and configured DRF defaults. It does not execute the endpoints, inspect production permission assignments, inspect reverse-proxy access rules, or prove how external clients use the APIs. Before changing behavior, capture representative production request/response examples and confirm the authorization model with the application owner.
