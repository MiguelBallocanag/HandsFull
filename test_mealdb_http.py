"""Offline checks for the verified HTTPS transport."""
import json
import ssl
import unittest
from unittest.mock import patch, MagicMock
import mealdb_http as http


class MealDBHTTPTests(unittest.TestCase):
    def test_search_parses_response(self):
        with patch.object(http, 'fetch', return_value=json.dumps({'meals': None}).encode()) as fetch:
            self.assertEqual(http.search_recipes('fish & chips'), [])
            self.assertIn('fish+%26+chips', fetch.call_args.args[0])

    def test_only_allowed_https_hosts(self):
        for url in ('http://www.themealdb.com/a', 'https://example.org/a',
                    'https://www.themealdb.com@example.org/a', 'https://www.themealdb.com:444/a'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                http.fetch(url)

    def test_verified_context_and_timeout(self):
        with patch.object(http, 'build_opener') as build, patch.object(http, 'HTTPSHandler') as handler:
            response = MagicMock()
            response.__enter__.return_value.read.return_value = b'abc'
            build.return_value.open.return_value = response
            self.assertEqual(http.fetch('https://www.themealdb.com/a'), b'abc')
            context = handler.call_args.kwargs['context']
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.check_hostname)
            self.assertEqual(build.return_value.open.call_args.kwargs['timeout'], 10)

    def test_empty_and_oversized_response(self):
        with patch.object(http, 'build_opener') as build:
            read = build.return_value.open.return_value.__enter__.return_value.read
            for data in (b'', b'x' * (http.MAX_BYTES + 1)):
                read.return_value = data
                with self.assertRaises(ValueError):
                    http.fetch('https://www.themealdb.com/a')


if __name__ == '__main__':
    unittest.main()
