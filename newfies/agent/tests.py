#
# Newfies-Dialer License
# http://www.newfies-dialer.org
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this file,
# You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (C) 2011-2015 Star2Billing S.L.
#
# The primary maintainer of this project is
# Arezqui Belaid <info@star2billing.com>
#
"""Authorization tests for the agent REST API (agent-rest-api/).

Two managers (tenants) each own a campaign with one subscriber and one agent.
Nobody may read or change the other tenant's / the other agent's data.
"""
import json
import uuid

from django.contrib.auth.models import User
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase

from agent.models import AgentProfile
from callcenter.models import CallAgent
from dialer_campaign.models import Campaign, Subscriber
from dialer_cdr.models import Callrequest

API = '/agent-rest-api/'
JSON = {'HTTP_ACCEPT': 'application/json'}


def _results(response):
    """List payload, whether or not the API paginated it."""
    data = json.loads(response.content)
    return data['results'] if isinstance(data, dict) and 'results' in data else data


class AgentApiAuthorizationTest(TestCase):

    fixtures = ['auth_user.json', 'gateway.json', 'dialer_setting.json',
                'user_profile.json', 'phonebook.json', 'contact.json',
                'survey.json', 'dnc_list.json', 'dnc_contact.json',
                'campaign.json', 'subscriber.json']

    def setUp(self):
        # Throwaway credentials for the Django test client only.
        self.pw = uuid.uuid4().hex

        self.admin = User.objects.get(username='admin')
        self.manager_a = User.objects.get(username='manager')
        self.manager_b = User.objects.get(username='caluser')
        for user in (self.admin, self.manager_a, self.manager_b):
            user.set_password(self.pw)
            user.save()

        # One campaign (owner = manager) and one subscriber per tenant.
        Campaign.objects.filter(pk=1).update(user=self.manager_a)
        Campaign.objects.filter(pk=2).update(user=self.manager_b)
        self.sub_a = Subscriber.objects.get(pk=1)
        self.sub_b = Subscriber.objects.create(
            contact_id=1, campaign_id=2, duplicate_contact='640234999', status=1)

        self.agent_a = User.objects.create_user('agent_a', 'a@example.com', self.pw)
        self.agent_b = User.objects.create_user('agent_b', 'b@example.com', self.pw)
        self.outsider = User.objects.create_user('outsider', 'o@example.com', self.pw)
        self.profile_a = AgentProfile.objects.create(
            user=self.agent_a, manager_id=self.manager_a.pk, is_agent=True)
        self.profile_b = AgentProfile.objects.create(
            user=self.agent_b, manager_id=self.manager_b.pk, is_agent=True)

        # agent_a is on a call for tenant A's subscriber, agent_b for B's.
        content_type = ContentType.objects.get_for_model(User)
        for manager, subscriber, campaign_id, profile in (
                (self.manager_a, self.sub_a, 1, self.profile_a),
                (self.manager_b, self.sub_b, 2, self.profile_b)):
            callrequest = Callrequest.objects.create(
                user=manager, subscriber=subscriber, campaign_id=campaign_id,
                phone_number=subscriber.duplicate_contact,
                content_type=content_type, object_id=1)
            CallAgent.objects.create(callrequest=callrequest, agent=profile)

    def get(self, username, url):
        self.client.logout()
        if username:
            self.assertTrue(self.client.login(username=username, password=self.pw))
        return self.client.get(API + url, **JSON)

    # -- agent-queue-status/<agent_id>/ ------------------------------------

    def test_queue_status_requires_login(self):
        response = self.get(None, 'agent-queue-status/%d/' % self.agent_a.pk)
        self.assertIn(response.status_code, (401, 403))

    def test_queue_status_allowed_for_agent_manager_and_admin(self):
        url = 'agent-queue-status/%d/' % self.agent_a.pk
        for username in ('agent_a', 'manager', 'admin'):
            response = self.get(username, url)
            self.assertEqual(response.status_code, 200, username)
            self.assertEqual(json.loads(response.content)['subscriber_id'], self.sub_a.pk, username)

    def test_queue_status_denied_for_other_agents_and_tenants(self):
        url = 'agent-queue-status/%d/' % self.agent_a.pk
        for username in ('agent_b', 'caluser', 'outsider'):
            response = self.get(username, url)
            self.assertEqual(response.status_code, 403, username)
            self.assertNotIn('subscriber_id', response.content, username)

    # -- agent-subscriber/ --------------------------------------------------

    def test_subscriber_list_is_scoped_to_the_caller(self):
        expected = {
            'admin': {self.sub_a.pk, self.sub_b.pk},
            'manager': {self.sub_a.pk},       # owns campaign 1
            'caluser': {self.sub_b.pk},       # owns campaign 2
            'agent_a': {self.sub_a.pk},       # call routed to them
            'agent_b': {self.sub_b.pk},
            'outsider': set(),
        }
        for username, ids in expected.items():
            response = self.get(username, 'agent-subscriber/')
            self.assertEqual(response.status_code, 200, username)
            self.assertEqual({row['id'] for row in _results(response)}, ids, username)

    def test_subscriber_of_another_tenant_cannot_be_read_or_changed(self):
        url = API + 'agent-subscriber/%d/' % self.sub_a.pk
        for username in ('caluser', 'agent_b', 'outsider'):
            self.client.logout()
            self.assertTrue(self.client.login(username=username, password=self.pw))
            self.assertEqual(self.client.get(url, **JSON).status_code, 404, username)
            response = self.client.patch(url, json.dumps({'disposition': 9}),
                                         content_type='application/json', **JSON)
            self.assertEqual(response.status_code, 404, username)
        self.assertIsNone(Subscriber.objects.get(pk=self.sub_a.pk).disposition)

    def test_owner_and_routed_agent_can_update_their_subscriber(self):
        url = API + 'agent-subscriber/%d/' % self.sub_a.pk
        for username, value in (('manager', 5), ('agent_a', 6)):
            self.client.logout()
            self.assertTrue(self.client.login(username=username, password=self.pw))
            response = self.client.patch(url, json.dumps({'disposition': value}),
                                         content_type='application/json', **JSON)
            self.assertEqual(response.status_code, 200, username)
            self.assertEqual(Subscriber.objects.get(pk=self.sub_a.pk).disposition, value)

    def test_only_admin_can_create_or_delete_subscribers(self):
        url = API + 'agent-subscriber/%d/' % self.sub_a.pk
        self.assertTrue(self.client.login(username='manager', password=self.pw))
        response = self.client.post(API + 'agent-subscriber/', json.dumps({'status': 1}),
                                    content_type='application/json', **JSON)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.client.delete(url, **JSON).status_code, 403)
        self.assertTrue(Subscriber.objects.filter(pk=self.sub_a.pk).exists())

    # -- agents-profile/ ----------------------------------------------------

    def test_agent_profiles_are_scoped_to_the_caller(self):
        expected = {
            'admin': {self.agent_a.pk, self.agent_b.pk},
            'manager': {self.agent_a.pk},      # manager of agent_a only
            'caluser': {self.agent_b.pk},
            'agent_a': {self.agent_a.pk},      # themself only
            'agent_b': {self.agent_b.pk},
            'outsider': set(),
        }
        for username, user_ids in expected.items():
            response = self.get(username, 'agents-profile/')
            self.assertEqual(response.status_code, 200, username)
            self.assertEqual({row['user'] for row in _results(response)}, user_ids, username)

    def test_profile_write_paths_are_restricted(self):
        """Only admins create/delete profiles; nobody can re-point one."""
        url = API + 'agents-profile/%d/' % self.agent_a.pk
        spare = User.objects.create_user('spare', 's@example.com', self.pw)

        for username in ('manager', 'agent_a', 'outsider'):
            self.client.logout()
            self.assertTrue(self.client.login(username=username, password=self.pw))
            response = self.client.post(API + 'agents-profile/', json.dumps({'user': spare.pk, 'status': 1}),
                                        content_type='application/json', **JSON)
            self.assertEqual(response.status_code, 403, username)
            self.assertEqual(self.client.delete(url, **JSON).status_code, 403, username)
        self.assertFalse(AgentProfile.objects.filter(user=spare).exists())
        self.assertTrue(AgentProfile.objects.filter(user=self.agent_a).exists())

        # The agent may update their own profile but cannot hand it to another user.
        self.client.logout()
        self.assertTrue(self.client.login(username='agent_a', password=self.pw))
        self.client.patch(url, json.dumps({'user': spare.pk}),
                          content_type='application/json', **JSON)
        self.assertEqual(AgentProfile.objects.get(pk=self.profile_a.pk).user_id, self.agent_a.pk)

        # Another tenant's profile is invisible.
        self.client.logout()
        self.assertTrue(self.client.login(username='agent_b', password=self.pw))
        self.assertEqual(self.client.get(url, **JSON).status_code, 404)

    def test_put_cannot_create_or_overwrite_subscribers_for_non_admins(self):
        """DRF 2.x treats PUT on an unknown id as a create; it must stay admin-only."""
        for username in ('manager', 'caluser', 'agent_b', 'outsider'):
            self.client.logout()
            self.assertTrue(self.client.login(username=username, password=self.pw))
            for pk in (self.sub_a.pk, 987654):
                if username == 'manager' and pk == self.sub_a.pk:
                    continue  # the owner may update their own subscriber
                response = self.client.put(API + 'agent-subscriber/%d/' % pk,
                                           json.dumps({'status': 1, 'disposition': 7}),
                                           content_type='application/json', **JSON)
                self.assertIn(response.status_code, (403, 404), (username, pk))
        self.assertFalse(Subscriber.objects.filter(pk=987654).exists())
        self.assertIsNone(Subscriber.objects.get(pk=self.sub_a.pk).disposition)
        self.assertEqual(Subscriber.objects.get(pk=self.sub_a.pk).campaign_id, 1)
