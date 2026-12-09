import json
from pathlib import Path
from resqui.vocabulary import is_known_indicator_id

DEFAULT_CONFIG = {
    "indicators": [
        {
            "name": "software_has_license",
            "plugin": "HowFairIs",
            "@id": "https://w3id.org/everse/i/indicators/software_has_license",
        },
        {
            "name": "software_has_citation",
            "plugin": "CFFConvert",
            "@id": "https://w3id.org/everse/i/indicators/software_has_citation",
        },
        {
            "name": "has_ci_tests",
            "plugin": "OpenSSFScorecard",
            "@id": "https://w3id.org/everse/i/indicators/has_ci_tests",
        },
        {
            "name": "human_code_review_requirement",
            "plugin": "OpenSSFScorecard",
            "@id": "https://w3id.org/everse/i/indicators/human_code_review_requirement",
        },
        {
            "name": "has_published_package",
            "plugin": "OpenSSFScorecard",
            "@id": "https://w3id.org/everse/i/indicators/has_published_package",
        },
        {
            "name": "no_leaked_credentials",
            "plugin": "Gitleaks",
            "@id": "https://w3id.org/everse/i/indicators/no_leaked_credentials",
        },
    ]
}


def list_bundled_configurations():
    """Return the names of the bundled configurations."""
    config_dir = _bundled_configurations_dir()
    return sorted(
        str(path.relative_to(config_dir).with_suffix(""))
        for path in config_dir.rglob("*.json")
    )

def load_bundled_configuration(name):
    """Load a bundled configuration by name."""
    filepath = resolve_bundled_configuration(name)
    with open(filepath) as f:
        return json.load(f)

def _bundled_configurations_dir():
    """
    Return the directory containing the bundled configurations.

    In an installed wheel it lives inside the package:
        resqui/configurations

    In a source checkout it lives at the repository root:
        configurations/
    """
    package_dir = Path(__file__).resolve().parent / "configurations"
    if package_dir.is_dir():
        return package_dir

    source_dir = Path(__file__).resolve().parents[2] / "configurations"
    if source_dir.is_dir():
        return source_dir

    raise FileNotFoundError(
        "Bundled configurations are not available in this installation."
    )

def resolve_bundled_configuration(name):
    """
    Resolve a bundled configuration name to its JSON file path.

    Accepted forms:
        smp-escience-low
        smp-escience-low.json
        practical-smp-escience-center/smp-escience-low
    """
    config_dir = _bundled_configurations_dir()
    name = name.strip()

    if not name:
        raise FileNotFoundError("A bundled configuration name is required.")

    requested = Path(name)
    if requested.is_absolute() or ".." in requested.parts:
        raise FileNotFoundError(
            f"Bundled configuration names must be relative: '{name}'"
        )

    if not name.endswith(".json"):
        name += ".json"

    requested = Path(name)

    # Exact relative path, e.g. practical-smp-escience-center/smp-escience-low
    exact = config_dir / requested
    if exact.is_file():
        return exact

    # Lookup by filename, e.g. smp-escience-low
    matches = sorted(
        path for path in config_dir.rglob("*.json") if path.name == requested.name
    )

    if len(matches) == 1:
        return matches[0]

    if len(matches) > 1:
        match_list = ", ".join(
            str(path.relative_to(config_dir)) for path in matches
        )
        raise FileNotFoundError(
            f"Bundled configuration '{name}' is ambiguous: {match_list}"
        )

    available = sorted(
        str(path.relative_to(config_dir)) for path in config_dir.rglob("*.json")
    )
    raise FileNotFoundError(
        f"Bundled configuration '{name}' not found. "
        f"Available configurations: {', '.join(available)}"
    )


class Configuration:
    """
    A basic wrapper for the configuration.
    """

    def __init__(self, filepath=None, config_name=None):
        if filepath is not None and config_name is not None:
            raise ValueError("Use either -c <path> or -C/--config-name <name>, not both.")

        if config_name is not None:
            filepath = resolve_bundled_configuration(config_name)
            print(
                f"Loading bundled configuration '{config_name}' "
                f"from '{filepath}'."
            )
            with open(filepath) as f:
                self._cfg = json.load(f)

        elif filepath is None:
            print("Loading default configuration.")
            self._cfg = DEFAULT_CONFIG
        else:
            print(f"Loading configuration from '{filepath}'.")
            with open(filepath) as f:
                self._cfg = json.load(f)

        self._warn_about_unknown_ids()

    @property
    def dashverse_url(self):
        return self._cfg.get("dashverse_url")

    def _warn_about_unknown_ids(self):
        for indicator in self._cfg.get("indicators", []):
            indicator_id = indicator.get("@id")
            if not is_known_indicator_id(indicator_id):
                print(
                    f"Warning: indicator '{indicator.get('name')}' has an @id "
                    f"not found in the EVERSE indicator vocabulary: '{indicator_id}'"
                )
