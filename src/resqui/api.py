#!/usr/bin/env python3

import http.client
import os
from urllib.parse import urlsplit
from resqui.version import version

DEFAULT_ENDPOINT_URL = "https://api.dashverse.cloud"


class APIClient:
    def __init__(self, bearer_token=None, endpoint_url=None):
        if endpoint_url is None:
            endpoint_url = os.environ.get("DASHVERSE_URL", DEFAULT_ENDPOINT_URL)
        self.endpoint_url = endpoint_url
        if bearer_token is None:
            bearer_token = os.environ.get("DASHVERSE_TOKEN")
        if bearer_token is None or bearer_token == "":
            raise ValueError("Missing authentication token")
        self.headers = {
            "accept": "application/json",
            "Authorization": f"Bearer {bearer_token}",
            "Content-Type": "application/json",
            # TODO: turn this into minimal in production
            "Prefer": "return=representation",
            "User-Agent": f"resqui/{version}",
        }

    def post(self, payload):
        url = urlsplit(self.endpoint_url)
        if url.scheme == "http":
            conn = http.client.HTTPConnection(url.netloc)
        else:
            conn = http.client.HTTPSConnection(url.netloc)
        conn.request(
            "POST", url.path.rstrip("/") + "/assessment", payload, self.headers
        )
        res = conn.getresponse()
        status = res.status
        reason = res.reason
        data = res.read().decode("utf-8")
        if not (200 <= status < 300):
            raise RuntimeError(f"Request failed with {status} {reason}: {data}")
