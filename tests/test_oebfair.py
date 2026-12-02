import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from resqui.core import Context
from resqui.plugins.oebfair import OEBFAIR


class TestOEBFAIRExecute(unittest.TestCase):
    def _make_plugin(self):
        plugin = OEBFAIR.__new__(OEBFAIR)
        plugin.context = Context(github_token="token")
        plugin._cache = {}
        plugin.executor = MagicMock()
        return plugin

    def test_missing_assessment_includes_docker_output(self):
        plugin = self._make_plugin()
        plugin.executor.run.return_value = SimpleNamespace(
            returncode=1,
            stdout="",
            stderr=(
                "OEBFAIR failed: unable to fetch repository "
                "(TLS handshake timeout)"
            ),
        )

        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "resqui.plugins.oebfair.tempfile.mkdtemp",
                return_value=tmp,
            ):
                with self.assertRaises(FileNotFoundError) as ctx:
                    plugin.execute(
                        "https://github.com/oeg-upm/soca",
                        "abc123",
                    )

        message = str(ctx.exception)
        self.assertIn(
            "OEBFAIR did not generate the expected assessment file",
            message,
        )
        self.assertIn("Return code: 1", message)
        self.assertIn("TLS handshake timeout", message)

    def test_successful_run_returns_assessment(self):
        plugin = self._make_plugin()
        report = {"checks": [{"name": "listed_in_registry"}]}
        plugin.executor.run.return_value = SimpleNamespace(
            returncode=0,
            stdout="",
            stderr="",
        )

        with tempfile.TemporaryDirectory() as tmp:
            assessment_path = os.path.join(tmp, "oebfair_assessment.json")
            with open(assessment_path, "w") as f:
                json.dump(report, f)

            with patch(
                "resqui.plugins.oebfair.tempfile.mkdtemp",
                return_value=tmp,
            ):
                result = plugin.execute(
                    "https://github.com/oeg-upm/soca",
                    "abc123",
                )

        self.assertEqual(result, report)


if __name__ == "__main__":
    unittest.main()