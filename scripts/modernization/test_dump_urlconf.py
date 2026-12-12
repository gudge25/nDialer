from __future__ import print_function

import os
import sys
import unittest

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import dump_urlconf


class FakeRegex(object):
    def __init__(self, pattern):
        self.pattern = pattern


class FakePattern(object):
    def __init__(self, regex, name=None, callback=None, default_args=None):
        self.regex = FakeRegex(regex)
        self.name = name
        self.callback = callback
        self.default_args = default_args or {}


class FakeResolver(FakePattern):
    def __init__(self, regex, patterns, namespace=None, app_name=None,
                 default_kwargs=None):
        FakePattern.__init__(self, regex)
        self.url_patterns = patterns
        self.namespace = namespace
        self.app_name = app_name
        self.default_kwargs = default_kwargs or {}


def sample_view(request):
    return None


class DumpUrlconfTests(unittest.TestCase):
    def test_nested_patterns_keep_full_regex_and_include_order(self):
        patterns = [
            FakeResolver('^api/', [
                FakePattern('^items/$', name='item-list',
                            callback=sample_view),
                FakePattern('^items/(\\d+)/$', name='item-detail',
                            callback=sample_view),
            ], namespace='v1', app_name='api'),
            FakePattern('^health/$', name='health', callback=sample_view),
        ]

        routes = list(dump_urlconf._walk(patterns))

        self.assertEqual(
            [route['regex'] for route in routes],
            ['^api/items/)
        self.assertEqual(
            [route['order'] for route in routes],
            [[0, 0], [0, 1], [1]])
        self.assertEqual(routes[0]['namespaces'], ['v1'])
        self.assertEqual(routes[0]['app_names'], ['api'])
        self.assertEqual(routes[0]['name'], 'item-list')
        self.assertEqual(routes[0]['callback'], 'test_dump_urlconf.sample_view')

    def test_parent_and_leaf_defaults_are_preserved(self):
        patterns = [FakeResolver(
            '^api/', [FakePattern('^items/$', name='items',
                                  callback=sample_view,
                                  default_args={'format': 'json'})],
            default_kwargs={'tenant': 'default'})]

        route = list(dump_urlconf._walk(patterns))[0]

        self.assertEqual(route['default_args'], {
            'format': "'json'",
            'tenant': "'default'",
        })


if __name__ == '__main__':
    unittest.main()
, '^api/items/(\\d+)/)
        self.assertEqual(
            [route['order'] for route in routes],
            [[0, 0], [0, 1], [1]])
        self.assertEqual(routes[0]['namespaces'], ['v1'])
        self.assertEqual(routes[0]['app_names'], ['api'])
        self.assertEqual(routes[0]['name'], 'item-list')
        self.assertEqual(routes[0]['callback'], 'test_dump_urlconf.sample_view')

    def test_parent_and_leaf_defaults_are_preserved(self):
        patterns = [FakeResolver(
            '^api/', [FakePattern('^items/$', name='items',
                                  callback=sample_view,
                                  default_args={'format': 'json'})],
            default_kwargs={'tenant': 'default'})]

        route = list(dump_urlconf._walk(patterns))[0]

        self.assertEqual(route['default_args'], {
            'format': "'json'",
            'tenant': "'default'",
        })


if __name__ == '__main__':
    unittest.main()
, '^health/)
        self.assertEqual(
            [route['order'] for route in routes],
            [[0, 0], [0, 1], [1]])
        self.assertEqual(routes[0]['namespaces'], ['v1'])
        self.assertEqual(routes[0]['app_names'], ['api'])
        self.assertEqual(routes[0]['name'], 'item-list')
        self.assertEqual(routes[0]['callback'], 'test_dump_urlconf.sample_view')

    def test_parent_and_leaf_defaults_are_preserved(self):
        patterns = [FakeResolver(
            '^api/', [FakePattern('^items/$', name='items',
                                  callback=sample_view,
                                  default_args={'format': 'json'})],
            default_kwargs={'tenant': 'default'})]

        route = list(dump_urlconf._walk(patterns))[0]

        self.assertEqual(route['default_args'], {
            'format': "'json'",
            'tenant': "'default'",
        })


if __name__ == '__main__':
    unittest.main()
])
        self.assertEqual(
            [route['order'] for route in routes],
            [[0, 0], [0, 1], [1]])
        self.assertEqual(routes[0]['namespaces'], ['v1'])
        self.assertEqual(routes[0]['app_names'], ['api'])
        self.assertEqual(routes[0]['name'], 'item-list')
        self.assertEqual(routes[0]['callback'], 'test_dump_urlconf.sample_view')

    def test_parent_and_leaf_defaults_are_preserved(self):
        patterns = [FakeResolver(
            '^api/', [FakePattern('^items/$', name='items',
                                  callback=sample_view,
                                  default_args={'format': 'json'})],
            default_kwargs={'tenant': 'default'})]

        route = list(dump_urlconf._walk(patterns))[0]

        self.assertEqual(route['default_args'], {
            'format': "'json'",
            'tenant': "'default'",
        })


if __name__ == '__main__':
    unittest.main()
