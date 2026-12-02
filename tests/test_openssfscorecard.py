import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from resqui.core import Context
from resqui.plugins.openssfscorecard import OpenSSFScorecard


class TestOpenSSFScorecardExecute(unittest.TestCase):
    def _make_plugin(self):
        plugin = OpenSSFScorecard.__new__(OpenSSFScorecard)
        plugin.context = Context(github_token="token")
        plugin._cache = {}
        return plugin

    @patch("resqui.plugins.openssfscorecard.subprocess.run")
    def test_empty_stdout_includes_stderr(self, run):
        stderr = (
            "Skipping https://github.com/oeg-upm/AstreaRun: run: "
            'repo unreachable: Get "https://api.github.com/repos/oeg-upm/AstreaRun": '
            "internal error: TLS handshake timeout"
        )
        run.return_value = SimpleNamespace(
            returncode=0,
            stdout="",
            stderr=stderr,
        )

        with self.assertRaises(ValueError) as ctx:
            self._make_plugin().execute(
                "https://github.com/oeg-upm/AstreaRun",
                "abc123",
            )

        message = str(ctx.exception)
        self.assertIn("No output received from Scorecard.", message)
        self.assertIn("Scorecard stderr:", message)
        self.assertIn(stderr, message)

    @patch("resqui.plugins.openssfscorecard.subprocess.run")
    def test_valid_json_is_returned(self, run):
        payload = {
            "checks": [
                {"name": "CI-Tests", "score": 10},
            ]
        }
        run.return_value = SimpleNamespace(
            returncode=0,
            stdout=json.dumps(payload),
            stderr="",
        )

        result = self._make_plugin().execute(
            "https://github.com/example/repo",
            "abc123",
        )

        self.assertEqual(result, payload)


if __name__ == "__main__":
    unittest.main()