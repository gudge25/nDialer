#!/usr/bin/env python
"""
Executable route contract checks for the legacy Django 1.7 URLconf.

Run in the legacy app environment:
    PYTHONPATH=newfies \
    DJANGO_SETTINGS_MODULE=newfies_dialer.settings_docker \
        python scripts/modernization/check_url_contract.py

These tests intentionally assert externally visible paths and names, not
implementation details of individual views. Keep this baseline stable while
migrating URL modules; explain intentional contract changes explicitly.
"""

from __future__ import print_function

import os
import unittest


os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE',
    'newfies_dialer.settings_docker')

import django
if hasattr(django, 'setup'):
    django.setup()

from django.core.urlresolvers import resolve, reverse


class LegacyUrlContractTests(unittest.TestCase):

    def assert_resolves(self, path, expected_name=None, expected_kwargs=None):
        match = resolve(path)
        self.assertEqual(
            match.url_name, expected_name,
            'Unexpected URL name for %s: %r' % (path, match.url_name))
        if expected_kwargs is not None:
            self.assertEqual(match.kwargs, expected_kwargs)
        return match

    def test_frontend_and_authentication_routes(self):
        self.assert_resolves('/', 'index')
        self.assert_resolves('/accounts/login/', 'auth_login')
        self.assert_resolves(
            '/accounts/password/change/', 'auth_password_change')
        self.assert_resolves(
            '/accounts/password/change/done/',
            'auth_password_change_done')

    def test_campaign_contact_and_cdr_routes(self):
        # These legacy patterns intentionally have no route names.
        self.assert_resolves('/campaign/', 'dialer_campaign.views.campaign_list')
        self.assert_resolves('/campaign/123/', 'dialer_campaign.views.campaign_change')
        self.assert_resolves('/phonebook/', 'dialer_contact.views.phonebook_list')
        self.assert_resolves('/voipcall_report/', 'dialer_cdr.views.voipcall_report')

    def test_module_routes(self):
        self.assert_resolves('/module/calendar/', 'calendar_list')
        self.assert_resolves('/module/audio/', 'dialer_audio.views.audio_list')
        self.assert_resolves('/module/dnc_list/', 'dnc.views.dnc_list')
        self.assert_resolves('/module/survey/', 'survey.views.survey_list')
        self.assert_resolves('/sms_dashboard/', 'mod_sms.views.sms_dashboard')

    def test_agent_and_rest_api_routes(self):
        self.assert_resolves(
            '/agent-rest-api/agent-queue-status/123/',
            'agent_queue_status',
            {'agent_id': '123'})
        self.assert_resolves('/rest-api/subcampaign/', 'subscriber_campaign')
        self.assert_resolves('/rest-api/bulkcontact/', 'bulk_contact')
        # The DRF router root is part of the public API surface.
        self.assert_resolves('/rest-api/', 'api-root')


    def test_rest_api_router_list_and_detail_routes(self):
        cases = (
            ('/rest-api/users/', 'user-list', {}),
            ('/rest-api/users/42/', 'user-detail', {'pk': '42'}),
            ('/rest-api/campaigns/', 'campaign-list', {}),
            ('/rest-api/campaigns/42/', 'campaign-detail', {'pk': '42'}),
            ('/rest-api/contact/', 'contact-list', {}),
            ('/rest-api/contact/42/', 'contact-detail', {'pk': '42'}),
            ('/rest-api/callrequest/', 'callrequest-list', {}),
            ('/rest-api/callrequest/42/', 'callrequest-detail', {'pk': '42'}),
            ('/rest-api/phonebook/', 'phonebook-list', {}),
            ('/rest-api/phonebook/42/', 'phonebook-detail', {'pk': '42'}),
            ('/rest-api/dnc-list/', 'dnc-list', {}),
            ('/rest-api/dnc-list/42/', 'dnc-detail', {'pk': '42'}),
            ('/rest-api/sms-campaigns/', 'smscampaign-list', {}),
            ('/rest-api/sms-campaigns/42/', 'smscampaign-detail', {'pk': '42'}),
        )
        for path, name, kwargs in cases:
            match = self.assert_resolves(path, name, kwargs)
            self.assertTrue(
                match.func,
                'Expected a callable view for %s' % path)

    def test_agent_api_router_and_authentication_routes(self):
        cases = (
            ('/agent-rest-api/agents-profile/', 'agentprofile-list', {}),
            ('/agent-rest-api/agents-profile/42/', 'agentprofile-detail',
             {'user_id': '42'}),
            ('/agent-rest-api/agents-password/', 'agents_password-list', {}),
            ('/agent-rest-api/agent-subscriber/', 'agent_subscriber-list', {}),
            ('/agent-rest-api/api-auth/login/', 'login',\n             {'template_name': 'rest_framework/login.html'}),
            ('/agent-rest-api/api-auth/logout/', 'logout',\n             {'template_name': 'rest_framework/login.html'}),
        )
        for path, name, kwargs in cases:
            self.assert_resolves(path, name, kwargs)

    def test_registration_and_language_routes(self):
        self.assert_resolves(
            '/accounts/activate/complete/', 'registration_activation_complete')
        self.assert_resolves(
            '/accounts/activate/test-key/', 'registration_activate',
            {'activation_key': 'test-key'})
        self.assert_resolves(
            '/accounts/register/complete/', 'registration_complete')
        self.assert_resolves('/i18n/setlang/', 'set_language')

    def test_sms_and_contact_workflow_routes(self):
        self.assert_resolves(
            '/sms_campaign/add/', 'mod_sms.views.sms_campaign_add')
        self.assert_resolves(
            '/sms_report/', 'mod_sms.views.sms_report')
        self.assert_resolves(
            '/contact/add/', 'dialer_contact.views.contact_add')
        self.assert_resolves(
            '/phonebook/contact_count/',
            'dialer_contact.views.get_contact_count')
        self.assert_resolves(
            '/subscribers/', 'dialer_campaign.views.subscriber_list')
        self.assert_resolves(
            '/export_voipcall_report/',
            'dialer_cdr.views.export_voipcall_report')

    def test_appointment_and_survey_workflow_routes(self):
        self.assert_resolves('/module/event/', 'event_list')
        self.assert_resolves('/module/event/add/', 'event_add')
        self.assert_resolves('/module/alarm/', 'alarm_list')
        self.assert_resolves('/module/calendar_setting/', 'calendar_setting_list')
        self.assert_resolves(
            '/section/delete/abc/', 'survey.views.section_delete',
            {'id': 'abc'})
        self.assert_resolves(
            '/survey_report/', 'survey.views.survey_report')

    def test_named_routes_reverse_to_expected_paths(self):
        expected = (
            ('index', {}, '/'),
            ('auth_login', {}, '/accounts/login/'),
            ('auth_password_change', {}, '/accounts/password/change/'),
            ('calendar_list', {}, '/module/calendar/'),
            ('agent_queue_status', {'agent_id': 123},
             '/agent-rest-api/agent-queue-status/123/'),
            ('bulk_contact', {}, '/rest-api/bulkcontact/'),
        )
        for name, kwargs, path in expected:
            self.assertEqual(
                reverse(name, kwargs=kwargs), path,
                'Unexpected reverse() result for %s' % name)


if __name__ == '__main__':
    unittest.main(verbosity=2)
