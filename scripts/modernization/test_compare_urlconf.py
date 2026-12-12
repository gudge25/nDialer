from __future__ import print_function

import os
import sys
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import compare_urlconf


def route(regex, name=None, callback='views.example'):
    return {
        'regex': regex,
        'name': name,
        'callback': callback,
        'namespaces': [],
        'app_names': [],
        'default_args': {},
        'order': [],
    }


def snapshot(routes):
    return {'route_count': len(routes), 'routes': routes}


class CompareUrlconfTests(unittest.TestCase):
    def test_identical_snapshots_have_no_diff(self):
        before = snapshot([route('^a/$'), route('^b/$')])
        after = snapshot([route('^a/$'), route('^b/$')])

        result = compare_urlconf.compare_snapshots(before, after)

        self.assertFalse(result['changed'])
        self.assertFalse(result['order_changed'])
        self.assertEqual(result['added'], [])
        self.assertEqual(result['removed'], [])

    def test_addition_and_removal_are_reported(self):
        before = snapshot([route('^a/$'), route('^b/$')])
        after = snapshot([route('^a/$'), route('^c/$')])

        result = compare_urlconf.compare_snapshots(before, after)

        self.assertEqual([item['regex'] for item in result['added']],
                         ['^c/$'])
        self.assertEqual([item['regex'] for item in result['removed']],
                         ['^b/$'])
        self.assertTrue(result['changed'])

    def test_relative_order_change_is_detected(self):
        before = snapshot([route('^a/$'), route('^b/$'), route('^c/$')])
        after = snapshot([route('^b/$'), route('^a/$'), route('^c/$')])

        result = compare_urlconf.compare_snapshots(before, after)

        self.assertTrue(result['order_changed'])
        self.assertTrue(result['changed'])
        self.assertEqual(result['added'], [])
        self.assertEqual(result['removed'], [])

    def test_duplicate_routes_are_compared_as_a_multiset(self):
        before = snapshot([route('^a/$'), route('^a/$'), route('^b/$')])
        after = snapshot([route('^a/$'), route('^b/$')])

        result = compare_urlconf.compare_snapshots(before, after)

        self.assertEqual(len(result['removed']), 1)
        self.assertEqual(result['removed'][0]['regex'], '^a/$')

    def test_new_route_does_not_fake_an_order_change(self):
        before = snapshot([route('^a/$'), route('^b/$')])
        after = snapshot([route('^a/$'), route('^new/$'), route('^b/$')])

        result = compare_urlconf.compare_snapshots(before, after)

        self.assertFalse(result['order_changed'])
        self.assertEqual(len(result['added']), 1)


if __name__ == '__main__':
    unittest.main()
