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


## Focused agent API authorization review

A second source pass traced the agent API views to their permission class and serializer definitions. This adds concrete consequences to the initial risk inventory; it remains a static review and is not an authorization change.

| Endpoint / view | Observed implementation | Risk / migration requirement |
|---|---|---|
| `agent-rest-api/agents-profile/` | `AgentProfileViewSet` is a full `ModelViewSet`; its queryset contains every non-staff/non-superuser profile. It declares `permissions`, not `permission_classes`, so DRF ignores that declaration and falls back to global `IsAuthenticated`. | An authenticated caller can reach profile list/detail and update/delete actions without an owner/supervisor object policy. The serializer exposes `status` and the writable `user` relation. Restrict queryset and actions by the agreed manager/agent ownership model; make user assignment server-controlled. |
| `agent-rest-api/agent-subscriber/` | `AgentSubscriberViewSet` is a full `ModelViewSet`, starts from `Subscriber.objects.all()`, and declares `permissions` instead of `permission_classes`. | Global `IsAuthenticated` is the effective permission. If the serializer can be initialized, list/detail and write actions are not scoped to the caller. Additionally, the serializer declares an `agent` field and filters `fields['agent']`, but the checked `Subscriber` model currently has its `agent` ForeignKey commented out. Verify the deployed schema/model lineage before porting; do not silently add a field or change the schema. |
| `agent-rest-api/agent-queue-status/<agent_id>/` | `AgentQueueStatusViewSet` accepts an arbitrary `agent_id`; it checks only that the agent exists, then returns the latest call's campaign script/disposition metadata and contact details. Its `permissions` attribute is ignored; the effective permission is global `IsAuthenticated`. | Cross-agent contact/call data disclosure is possible at the view layer. Require caller-to-agent ownership or an explicitly authorized supervisor relationship before querying or serializing any call data. Test both direct ID substitution and missing/empty call cases. |
| `agent-rest-api/agents-password/` | `AgentPasswordViewSet` correctly declares `permission_classes = (IsAuthenticated, IsOwnerOrReadOnly)`; the object permission allows safe reads to any authenticated user and restricts writes to `obj.id == request.user.id`. | The intended write restriction is present, but the list/read surface and password masking still need regression tests. DRF 3 password-field rewrite must preserve hidden placeholder and empty-value semantics without relying on `parent.object`. |
| `rest-api/users/` | Read-only viewset over all users; serializer returns username, names, email and groups. Its `authentication` attribute is ignored; global defaults apply. | Any globally authenticated API caller can enumerate these user attributes unless deployment policy narrows access elsewhere. Confirm intended visibility and explicitly enforce the approved role policy. |
| `rest-api/subscriber/` | Explicit APIView uses a per-user phonebook lookup and filters campaigns by `request.user`; it creates a contact and subscribers as a compound operation. It declares `authentication`, not `authentication_classes`, and has no explicit permission class. | The global authenticated default is effective; the owner-scoped phonebook/campaign lookups are positive controls to preserve. Move to `request.data`, add transaction coverage, validate all referenced objects and ensure duplicate handling does not swallow unrelated database errors. |

### Additional implementation observations

- `IsOwnerOrReadOnly` deliberately allows safe reads for any authenticated user. Do not describe the password endpoint as fully private: only writes are owner-restricted by this object permission.
- `AgentProfileSerializer` permits writes to both `status` and `user`; its field queryset allows any non-staff/non-superuser agent. This is a second, independent reason that the profile endpoint needs server-side ownership and assignment rules.
- `AgentAuthTokenSerializer` validates that the user is active and has an `AgentProfile(is_agent=True)`. The login view uses legacy `request.DATA` and `serializer.object`, then establishes a Django session and creates/reuses a token. The migration must preserve the three-part contract only if confirmed as required by the deployed agent client.
- The checked `Subscriber` model has no active `agent` field in this branch; the field is commented out. The serializer's reference to `agent` is therefore an unresolved model/serializer inconsistency. Verify actual migrations and production schema before deciding whether this is stale code or a deployment-specific difference.
- The API's global permission default is `IsAuthenticated`; the misspelled per-view `permissions` declarations do not create an additional permission layer. Do not treat authentication as authorization.

### Security gate before DRF 3 implementation

Do not change these endpoints as a mechanical framework port. First agree and record:
1. Whether agents may view only their own profile and subscriber records, and whether managers may view their managed agents.
2. Which manager/supervisor roles may request another agent's queue status.
3. Whether users/groups/email are intentionally visible to every authenticated API user.
4. Whether agent profile user assignment is ever client-controlled.
5. Whether the `Subscriber.agent` relation exists in any supported production schema.

Then implement explicit `authentication_classes`, `permission_classes`, filtered querysets and server-side ownership assignment, with tests for anonymous, agent-self, agent-other, manager-own-team, manager-other-team and superuser cases. Keep any deliberate response-contract changes separately reviewed and documented.
