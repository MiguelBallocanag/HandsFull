"""Verified HTTPS transport for TheMealDB, independent of Qt's TLS plugins."""
import json
import ssl
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPSHandler, HTTPRedirectHandler
from urllib.error import HTTPError
from mealdb import search_url, parse_results

HOSTS = {'www.themealdb.com', 'themealdb.com'}
MAX_BYTES = 5_000_000


def _allowed(url):
    parts = urlsplit(url)
    return (parts.scheme == 'https' and parts.hostname in HOSTS
            and parts.username is None and parts.password is None
            and parts.port in (None, 443))


class _SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _allowed(newurl):
            raise HTTPError(req.full_url, code, 'Unexpected redirect', headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url):
    """Fetch a bounded response using normal HTTPS certificate verification."""
    if not _allowed(url):
        raise ValueError('Unexpected TheMealDB URL')
    context = ssl.create_default_context()
    opener = build_opener(HTTPSHandler(context=context), _SafeRedirect())
    request = Request(url, headers={'User-Agent': 'HandsFull/1.0', 'Accept': '*/*'})
    with opener.open(request, timeout=10) as response:
        data = response.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError('Empty or oversized response')
    return data


def search_recipes(query):
    return parse_results(json.loads(fetch(search_url(query))))


def fetch_image(url):
    # The API supplies the original image URL; no Qt plugins are needed to fetch it.
    return fetch(url)
