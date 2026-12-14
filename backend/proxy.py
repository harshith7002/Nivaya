"""Trust the Cloudflare Worker in front of the API, and nobody else.

The site calls its own origin; the worker (frontend/worker/index.js) proxies /api/* here and adds the
visitor's IP (X-Client-IP) and country (X-Client-Country), with X-Proxy-Secret = PROXY_SECRET. Requests
that reach the backend directly can send those headers too, so they are used only when the secret matches.
"""
import hmac
import ipaddress

import countries

COUNTRY_KEY = "nivaya.client_country"


class TrustedProxy:
    """WSGI middleware. Runs after ProxyFix, so it overrides REMOTE_ADDR only for signed worker requests."""

    def __init__(self, app, secret):
        self.app = app
        self.secret = (secret or "").encode()

    def __call__(self, environ, start_response):
        given = environ.pop("HTTP_X_PROXY_SECRET", "").encode()
        ip = environ.pop("HTTP_X_CLIENT_IP", "")
        country = environ.pop("HTTP_X_CLIENT_COUNTRY", "")
        if self.secret and given and hmac.compare_digest(given, self.secret):
            try:
                environ["REMOTE_ADDR"] = str(ipaddress.ip_address(ip.strip()))
            except ValueError:
                pass  # keep the address the request came from
            environ[COUNTRY_KEY] = countries.clean(country)
            environ["nivaya.via_proxy"] = True
        return self.app(environ, start_response)


def client_country(request):
    """The visitor's country: from the trusted worker, else Cloudflare's own header if present."""
    if request.environ.get("nivaya.via_proxy"):
        return request.environ.get(COUNTRY_KEY)
    return countries.clean(request.headers.get("CF-IPCountry"))
