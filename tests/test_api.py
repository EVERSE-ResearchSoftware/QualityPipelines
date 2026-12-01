import unittest
from unittest.mock import MagicMock, patch

from resqui.api import APIClient, DEFAULT_ENDPOINT_URL


class TestAPIClientEndpoint(unittest.TestCase):
    def test_default_endpoint(self):
        with patch.dict("os.environ", {}, clear=True):
            api = APIClient("tok")
        self.assertEqual(api.endpoint_url, DEFAULT_ENDPOINT_URL)

    def test_endpoint_from_env(self):
        with patch.dict("os.environ", {"DASHVERSE_URL": "http://localhost:3000"}):
            api = APIClient("tok")
        self.assertEqual(api.endpoint_url, "http://localhost:3000")

    def test_explicit_endpoint_overrides_env(self):
        with patch.dict("os.environ", {"DASHVERSE_URL": "http://localhost:3000"}):
            api = APIClient("tok", "https://example.org")
        self.assertEqual(api.endpoint_url, "https://example.org")

    def _post(self, endpoint_url):
        response = MagicMock(status=201, reason="Created")
        response.read.return_value = b"{}"
        with patch("http.client.HTTPConnection") as http:
            with patch("http.client.HTTPSConnection") as https:
                for conn in (http, https):
                    conn.return_value.getresponse.return_value = response
                APIClient("tok", endpoint_url).post("{}")
        return http, https

    def test_post_uses_http(self):
        http, https = self._post("http://160.40.71.177:3000")
        http.assert_called_once_with("160.40.71.177:3000")
        https.assert_not_called()
        self.assertEqual(http.return_value.request.call_args[0][1], "/assessment")

    def test_post_uses_https_with_path_prefix(self):
        http, https = self._post("https://example.org/api/")
        https.assert_called_once_with("example.org")
        http.assert_not_called()
        self.assertEqual(https.return_value.request.call_args[0][1], "/api/assessment")
