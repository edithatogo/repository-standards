"""Anonymous, read-only web surface for the local CKAN instance."""

from pathlib import Path
from time import time

from wsgi import application as ckan_app

LEASE = Path("/run/publication/until")
STATUS = "/api/3/action/status_show"
PAGES = {
    "/",
    "/about",
    "/dataset",
    "/dataset/",
    "/catalogue.css",
    "/api/i18n/en",
    "/catalogue.svg",
    "/collections.svg",
    "/api/3/action/package_list",
    "/api/3/action/package_search",
    "/api/3/action/package_show",
}


def application(environ, start_response):
    def reject(code, reason):
        start_response(code, [("Content-Type", "text/plain"), ("Cache-Control", "no-store")])
        return [reason]

    if environ.get("REQUEST_METHOD") not in {"GET", "HEAD"}:
        return reject("405 Method Not Allowed", b"Read-only catalogue")
    path = environ.get("PATH_INFO", "")
    if path != STATUS:
        try:
            expires = int(LEASE.read_text())
        except (OSError, ValueError):
            expires = 0
        if expires <= time():
            return reject("503 Service Unavailable", b"Waiting for verified public metadata")
        if path not in PAGES and not path.startswith(("/base/", "/webassets/", "/dataset/")):
            return reject("404 Not Found", b"Unavailable in this catalogue")
    environ.pop("HTTP_AUTHORIZATION", None)
    environ.pop("HTTP_COOKIE", None)

    def anonymous(status, headers, exc_info=None):
        headers = [(k, v) for k, v in headers if k.lower() not in ("set-cookie", "cache-control")]
        headers.extend([("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer")])
        return start_response(status, headers, exc_info)

    return ckan_app(environ, anonymous)
