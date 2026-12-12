#!/usr/bin/env python
"""
Compare two JSON exports produced by dump_urlconf.py.

Compatible with Python 2.7 and Python 3. It compares route contracts as a
multiset (so duplicate routes are preserved) and separately detects changes
to the relative order of routes that exist in both snapshots.
"""

from __future__ import print_function

import argparse
import collections
import io
import json
import sys


IDENTITY_FIELDS = (
    'regex',
    'name',
    'callback',
    'namespaces',
    'app_names',
    'default_args',
)


def _identity(route):
    return json.dumps(
        [route.get(field) for field in IDENTITY_FIELDS],
        ensure_ascii=True,
        sort_keys=True,
        separators=(',', ':'))


def _ordered_common_routes(routes, common_counts):
    remaining = dict(common_counts)
    result = []
    for route in routes:
        key = _identity(route)
        if remaining.get(key, 0) > 0:
            result.append(key)
            remaining[key] -= 1
    return result


def compare_snapshots(before, after):
    """Return added/removed routes and whether shared routes changed order."""
    before_routes = before.get('routes', [])
    after_routes = after.get('routes', [])

    before_counts = collections.Counter(
        _identity(route) for route in before_routes)
    after_counts = collections.Counter(
        _identity(route) for route in after_routes)

    added_counts = after_counts - before_counts
    removed_counts = before_counts - after_counts
    common_counts = before_counts & after_counts

    before_common = _ordered_common_routes(before_routes, common_counts)
    after_common = _ordered_common_routes(after_routes, common_counts)

    added = []
    removed = []
    route_by_identity_before = dict(
        (_identity(route), route) for route in before_routes)
    route_by_identity_after = dict(
        (_identity(route), route) for route in after_routes)

    for key, count in sorted(added_counts.items()):
        added.extend([route_by_identity_after[key]] * count)
    for key, count in sorted(removed_counts.items()):
        removed.extend([route_by_identity_before[key]] * count)

    return {
        'before_count': len(before_routes),
        'after_count': len(after_routes),
        'added': added,
        'removed': removed,
        'order_changed': before_common != after_common,
        'changed': bool(added or removed or before_common != after_common),
    }


def _load(path):
    with io.open(path, 'r', encoding='utf-8') as stream:
        return json.load(stream)


def main():
    parser = argparse.ArgumentParser(
        description='Compare two dump_urlconf.py JSON snapshots.')
    parser.add_argument('before', help='Path to the legacy/baseline snapshot')
    parser.add_argument('after', help='Path to the candidate snapshot')
    parser.add_argument(
        '--max-details', type=int, default=25,
        help='Maximum added/removed route examples to print (default: 25)')
    parser.add_argument(
        '--fail-on-diff', action='store_true',
        help='Exit with status 1 when any route contract difference is found')
    args = parser.parse_args()

    result = compare_snapshots(_load(args.before), _load(args.after))
    print('Routes: %d -> %d' % (
        result['before_count'], result['after_count']))
    print('Added: %d' % len(result['added']))
    for route in result['added'][:args.max_details]:
        print('  + %s [%s] %s' % (
            route.get('regex'), route.get('name'), route.get('callback')))
    print('Removed: %d' % len(result['removed']))
    for route in result['removed'][:args.max_details]:
        print('  - %s [%s] %s' % (
            route.get('regex'), route.get('name'), route.get('callback')))
    print('Relative order changed: %s' % (
        'yes' if result['order_changed'] else 'no'))

    if args.fail_on_diff and result['changed']:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
