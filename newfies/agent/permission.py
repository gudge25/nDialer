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
from django.db.models import Q
from rest_framework import permissions

from agent.models import Agent, AgentProfile
from dialer_campaign.models import Subscriber
from dialer_cdr.models import Callrequest


class IsOwnerOrReadOnly(permissions.BasePermission):

    """
    Custom permission to only allow owners of an object to edit it.
    """

    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed to any request,
        # so we'll always allow GET, HEAD or OPTIONS requests.
        if request.method in permissions.SAFE_METHODS:
            return True

        # Write permissions are only allowed to the owner of the agent to change his password
        return obj.id == request.user.id


def is_admin_user(user):
    """True for an authenticated staff member or superuser."""
    return bool(user and user.is_authenticated() and (user.is_staff or user.is_superuser))


def can_access_agent(user, agent_id):
    """Who may read data about the agent ``agent_id``.

    Allowed: admins, the agent themself, and the manager (customer) the agent
    belongs to. Everybody else - including other agents and other managers -
    is refused.
    """
    if is_admin_user(user):
        return True
    try:
        agent_id = int(agent_id)
    except (TypeError, ValueError):
        return False
    if user.id == agent_id:
        return True
    return AgentProfile.objects.filter(user_id=agent_id, manager_id=user.id).exists()


def agent_profiles_for(user):
    """AgentProfile rows ``user`` is allowed to see: their own and, for a
    manager, those of the agents that belong to them. Admins see all of them
    (except other staff accounts, as before)."""
    qs = AgentProfile.objects.filter(user__is_staff=False, user__is_superuser=False)
    if is_admin_user(user):
        return qs
    return qs.filter(Q(user_id=user.id) | Q(manager_id=user.id))


def agents_for(user, include_staff=False):
    """Agent accounts ``user`` is allowed to see: themself and, for a manager,
    the agents that belong to them. Admins see every account (staff accounts
    only when ``include_staff`` is set)."""
    qs = Agent.objects.all()
    if not include_staff:
        qs = qs.filter(is_staff=False, is_superuser=False)
    if is_admin_user(user):
        return qs
    own_agents = AgentProfile.objects.filter(manager_id=user.id).values('user_id')
    return qs.filter(Q(id=user.id) | Q(id__in=own_agents))


def subscribers_for(user):
    """Subscribers ``user`` is allowed to see.

    * admins: all of them
    * a manager (campaign owner): the subscribers of their own campaigns
    * an agent: every subscriber whose call has been routed to them. History
      is kept on purpose, so an agent can still record a disposition after
      the call has ended.
    """
    qs = Subscriber.objects.all()
    if is_admin_user(user):
        return qs
    routed_to_agent = Callrequest.objects.filter(
        callrequest_callagent__agent__user_id=user.id,
        subscriber__isnull=False).values('subscriber_id')
    return qs.filter(Q(campaign__user_id=user.id) | Q(id__in=routed_to_agent))


class CanAccessAgent(permissions.BasePermission):

    """For URLs that carry an ``agent_id``: only admins, that agent, or that
    agent's manager may proceed (see ``can_access_agent``)."""

    def has_permission(self, request, view):
        return can_access_agent(request.user, view.kwargs.get('agent_id'))


class AdminOnlyCreateDelete(permissions.BasePermission):

    """Creating and deleting records through the API is reserved to admins;
    everybody else may only read and update what the queryset lets them see."""

    def has_permission(self, request, view):
        if request.method in ('POST', 'DELETE'):
            return is_admin_user(request.user)
        return True


class ReadOnlyUnlessAdmin(permissions.BasePermission):

    """Everybody who is logged in may read; only admins may change anything."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return is_admin_user(request.user)
