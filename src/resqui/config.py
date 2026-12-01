import json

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


class Configuration:
    """
    A basic wrapper for the configuration.
    """

    def __init__(self, filepath=None):
        if filepath is None:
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
