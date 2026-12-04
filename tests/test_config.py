import json
import tempfile
import unittest
from unittest.mock import patch
import io  # noqa: F401

from resqui.config import (
    Configuration,
    DEFAULT_CONFIG,
    resolve_bundled_configuration,
)


class TestConfigurationDefaults(unittest.TestCase):
    def test_loads_default_config_when_no_filepath(self):
        with patch("builtins.print"):
            cfg = Configuration()
        self.assertEqual(cfg._cfg, DEFAULT_CONFIG)

    def test_default_config_has_indicators(self):
        with patch("builtins.print"):
            cfg = Configuration()
        self.assertIn("indicators", cfg._cfg)
        self.assertIsInstance(cfg._cfg["indicators"], list)
        self.assertGreater(len(cfg._cfg["indicators"]), 0)

    def test_default_config_indicator_has_required_keys(self):
        with patch("builtins.print"):
            cfg = Configuration()
        for indicator in cfg._cfg["indicators"]:
            with self.subTest(indicator=indicator.get("name")):
                self.assertIn("name", indicator)
                self.assertIn("plugin", indicator)
                self.assertIn("@id", indicator)


class TestConfigurationFromFile(unittest.TestCase):
    def _write_config(self, data):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            return f.name

    def test_loads_from_file(self):
        custom = {"indicators": [{"name": "has_license", "plugin": "X", "@id": "y"}]}
        path = self._write_config(custom)
        with patch("builtins.print"):
            cfg = Configuration(filepath=path)
        self.assertEqual(cfg._cfg, custom)

    def test_file_overrides_defaults(self):
        custom = {"indicators": []}
        path = self._write_config(custom)
        with patch("builtins.print"):
            cfg = Configuration(filepath=path)
        self.assertEqual(cfg._cfg["indicators"], [])


class TestConfigurationVocabularyValidation(unittest.TestCase):
    def _write_config(self, data):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            return f.name

    def test_warns_on_unknown_id(self):
        custom = {
            "indicators": [
                {
                    "name": "has_license",
                    "plugin": "HowFairIs",
                    "@id": "https://w3id.org/everse/i/indicators/license",
                }
            ]
        }
        path = self._write_config(custom)
        with patch("builtins.print") as mock_print:
            Configuration(filepath=path)
        warnings = [
            call.args[0]
            for call in mock_print.call_args_list
            if call.args and "Warning" in call.args[0]
        ]
        self.assertTrue(
            any("has_license" in w and "license" in w for w in warnings)
        )

    def test_no_warning_for_known_id(self):
        custom = {
            "indicators": [
                {
                    "name": "has_license",
                    "plugin": "HowFairIs",
                    "@id": "https://w3id.org/everse/i/indicators/software_has_license",
                }
            ]
        }
        path = self._write_config(custom)
        with patch("builtins.print") as mock_print:
            Configuration(filepath=path)
        warnings = [
            call.args[0]
            for call in mock_print.call_args_list
            if call.args and "Warning" in call.args[0]
        ]
        self.assertEqual(warnings, [])


    def test_default_config_has_no_vocabulary_warnings(self):
        with patch("builtins.print") as mock_print:
            Configuration()
        warnings = [
            call.args[0]
            for call in mock_print.call_args_list
            if call.args and "Warning" in call.args[0]
        ]
        self.assertEqual(warnings, [])


class TestConfigurationDashverseURL(unittest.TestCase):
    def test_default_is_none(self):
        with patch("builtins.print"):
            cfg = Configuration()
        self.assertIsNone(cfg.dashverse_url)

    def test_from_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            json.dump({"indicators": [], "dashverse_url": "http://localhost:3000"}, f)
        with patch("builtins.print"):
            cfg = Configuration(filepath=f.name)
        self.assertEqual(cfg.dashverse_url, "http://localhost:3000")


class TestBundledConfiguration(unittest.TestCase):
    def test_resolves_name_to_bundled_file(self):
        path = resolve_bundled_configuration("smp-escience-low")
        self.assertEqual(path.name, "smp-escience-low.json")
        self.assertTrue(path.is_file())

    def test_resolves_name_with_json_suffix(self):
        self.assertEqual(
            resolve_bundled_configuration("smp-escience-low.json"),
            resolve_bundled_configuration("smp-escience-low"),
        )

    def test_resolves_relative_path(self):
        self.assertEqual(
            resolve_bundled_configuration(
                "practical-smp-escience-center/smp-escience-low"
            ),
            resolve_bundled_configuration("smp-escience-low"),
        )

    def test_unknown_name_raises_and_lists_available(self):
        with self.assertRaises(FileNotFoundError) as ctx:
            resolve_bundled_configuration("does-not-exist")

        message = str(ctx.exception)
        self.assertIn("does-not-exist.json", message)
        self.assertIn("basic.json", message)

    def test_loads_bundled_configuration(self):
        with patch("builtins.print"):
            cfg = Configuration(config_name="smp-escience-low")

        self.assertIn("indicators", cfg._cfg)
        self.assertTrue(cfg._cfg["indicators"])

    def test_loads_bundled_configuration_with_suffix(self):
        with patch("builtins.print"):
            cfg = Configuration(config_name="smp-escience-low.json")

        self.assertTrue(cfg._cfg["indicators"])

    def test_rejects_filepath_and_config_name_together(self):
        with self.assertRaises(ValueError):
            Configuration(filepath="some.json", config_name="basic")