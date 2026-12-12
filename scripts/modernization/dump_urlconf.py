#!/usr/bin/env python
"""
Dump the active Django URL resolver tree as a deterministic JSON snapshot.

Run inside the legacy Django 1.7 environment, from the repository root:
    PYTHONPATH=newfies DJANGO_SETTINGS_MODULE=newfies_dialer.settings \
        python scripts/modernization/dump_urlconf.py --output /tmp/urlconf-before.json

The script intentionally uses APIs available in Django 1.7 and Python 2.7.
It does not modify the application or make HTTP requests.
"""

from __future__ import print_function

import argparse
import io
import json
import os
import sys


def _text(value):
    """Return a stable text representation on both Python 2 and Python 3."""
    if value is None:
        return None
    try:
        text_type = unicode  # noqa: F821 - Python 2
    except NameError:
        text_type = str
    if isinstance(value, text_type):
        return value
    return text_type(value)


def _pattern_text(pattern):
    regex = getattr(pattern, 'regex', None)
    if regex is None:
        return ''
    return _text(getattr(regex, 'pattern', regex))


def _strip_start_anchor(pattern):
    if pattern.startswith('^'):
        return pattern[1:]
    return pattern


def _callable_name(callback):
    if callback is None:
        return None

    view_class = getattr(callback, 'view_class', None)
    if view_class is not None:
        module = getattr(view_class, '__module__', '')
        name = getattr(view_class, '__name__', repr(view_class))
        return '%s.%s' % (module, name) if module else name

    module = getattr(callback, '__module__', '')
    name = getattr(callback, '__name__', None)
    if name is None:
        name = callback.__class__.__name__
    return '%s.%s' % (module, name) if module else _text(name)


def _defaults_repr(defaults):
    if not defaults:
        return {}
    return dict((key, repr(value)) for key, value in sorted(defaults.items()))


def _walk(patterns, prefix='', namespaces=None, app_names=None,
          inherited_defaults=None, order_prefix=None):
    """Yield leaf URL patterns in resolver order, preserving include order."""
    namespaces = list(namespaces or [])
    app_names = list(app_names or [])
    inherited_defaults = dict(inherited_defaults or {})
    order_prefix = list(order_prefix or [])

    for index, pattern in enumerate(patterns):
        order = order_prefix + [index]
        regex = _pattern_text(pattern)
        full_regex = (prefix + _strip_start_anchor(regex)
                      if prefix else regex)

        defaults = dict(inherited_defaults)
        defaults.update(getattr(pattern, 'default_args', None) or
                        getattr(pattern, 'default_kwargs', None) or {})

        nested = getattr(pattern, 'url_patterns', None)
        if nested is not None:
            child_namespaces = list(namespaces)
            child_app_names = list(app_names)
            namespace = getattr(pattern, 'namespace', None)
            app_name = getattr(pattern, 'app_name', None)
            if namespace:
                child_namespaces.append(_text(namespace))
            if app_name:
                child_app_names.append(_text(app_name))

            for route in _walk(
                    nested,
                    full_regex,
                    child_namespaces,
                    child_app_names,
                    defaults,
                    order):
                yield route
            continue

        callback = getattr(pattern, 'callback', None)
        yield {
            'order': order,
            'regex': full_regex,
            'name': _text(getattr(pattern, 'name', None)),
            'callback': _callable_name(callback),
            'namespaces': namespaces,
            'app_names': app_names,
            'default_args': _defaults_repr(defaults),
        }


def main():
    parser = argparse.ArgumentParser(
        description='Export active Django URL patterns to JSON.')
    parser.add_argument(
        '--settings',
        default=os.environ.get('DJANGO_SETTINGS_MODULE',
                               'newfies_dialer.settings'),
        help='Django settings module (default: DJANGO_SETTINGS_MODULE or '
             'newfies_dialer.settings)')
    parser.add_argument(
        '--output',
        help='Output JSON file; writes to stdout when omitted')
    args = parser.parse_args()

    os.environ['DJANGO_SETTINGS_MODULE'] = args.settings

    import django
    if hasattr(django, 'setup'):
        django.setup()

    from django.core.urlresolvers import get_resolver

    resolver = get_resolver(None)
    routes = list(_walk(resolver.url_patterns))

    snapshot = {
        'settings_module': args.settings,
        'root_urlconf': _text(getattr(
            __import__('django.conf', fromlist=['settings']).settings,
            'ROOT_URLCONF', None)),
        'route_count': len(routes),
        'routes': routes,
    }
    output = json.dumps(snapshot, ensure_ascii=True, indent=2)

    if args.output:
        with io.open(args.output, 'w', encoding='utf-8') as stream:
            try:
                output_text = unicode(output)  # noqa: F821 - Python 2
            except NameError:
                output_text = output
            stream.write(output_text)
            stream.write(u'\n')
    else:
        sys.stdout.write(output)
        sys.stdout.write('\n')


if __name__ == '__main__':
    main()
