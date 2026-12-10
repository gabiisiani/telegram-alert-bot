"""Retry network calls that fail for temporary reasons: dropped connections (Windows error 10054),
timeouts, rate limits (429) and server hiccups (5xx). Anything else fails immediately."""
import time

import requests

RETRY_STATUS = {429, 500, 502, 503, 504}


def call(fn, tries: int = 4, base_wait: float = 2.0, sleep=None) -> requests.Response:
    """`fn` makes ONE request and returns the response. Waits 2, 4, 8 s between tries."""
    sleep = sleep or time.sleep
    for attempt in range(tries):
        last = attempt == tries - 1
        try:
            resp = fn()
        except (requests.ConnectionError, requests.Timeout):
            if last:
                raise
            sleep(base_wait * 2 ** attempt)
            continue
        if resp.status_code in RETRY_STATUS and not last:
            retry_after = resp.headers.get("Retry-After", "")
            sleep(float(retry_after) if retry_after.isdigit() else base_wait * 2 ** attempt)
            continue
        return resp
    raise RuntimeError("unreachable")
