"""Talks to the transfer API of one instance. Only the `copy_clients` command uses it."""

import json
import time
from urllib import error, parse, request

from .errors import TransferRefused

TIMEOUT_SECONDS = 60
ATTEMPTS = 3
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


class _NoRedirect(request.HTTPRedirectHandler):
    """A redirect would carry the token to another address."""

    def redirect_request(self, *args, **kwargs):
        return None


class Remote:
    def __init__(self, address, token):
        parts = parse.urlsplit(address)
        if parts.scheme != "https" and not (parts.scheme == "http" and parts.hostname in LOCAL_HOSTS):
            raise TransferRefused(f"{address}: use https, so the token and the data cannot be read on the way.")
        self.base = address.rstrip("/") + "/api/transfer/"
        self.token = token

    def get(self, path, **query):
        return self._call(path, query)

    def post(self, path, payload, **query):
        return self._call(path, query, json.dumps(payload).encode())

    def _call(self, path, query, body=None):
        """Tries again after a network fault or a server error: sending the same page twice is safe (DTR-008)."""
        url = self.base + path + (f"?{parse.urlencode(query)}" if query else "")
        for attempt in range(1, ATTEMPTS + 1):
            try:
                status, answer = self.send(url, body)
            except OSError as fault:
                status, answer = 0, {"error": str(fault)}
            if status == 200:
                return answer
            if 0 < status < 500 or attempt == ATTEMPTS:
                raise TransferRefused(f"{url} answered {status or 'nothing'}: {answer.get('error', '')}")
            time.sleep(attempt)

    def send(self, url, body):
        """(status, JSON answer) of one request."""
        message = request.Request(url, data=body, headers={
            "Authorization": f"Bearer {self.token}", "Content-Type": "application/json",
        })
        try:
            with request.build_opener(_NoRedirect).open(message, timeout=TIMEOUT_SECONDS) as answer:
                return answer.status, json.load(answer)
        except error.HTTPError as refusal:
            try:
                return refusal.code, json.load(refusal)
            except ValueError:  # an HTML page: the address is wrong, or transfers are off there
                return refusal.code, {"error": "check the address and that transfers are on there"}
