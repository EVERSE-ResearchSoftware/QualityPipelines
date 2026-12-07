import json
import os
import shutil
import tempfile

from resqui.plugins.base import IndicatorPlugin, PluginRateLimitError
from resqui.core import CheckResult
from resqui.executors import DockerExecutor
from resqui.workspace import create_workspace
from resqui.tools import is_commit_hash, encode_cache_id


class RSFC(IndicatorPlugin):
    """Runs the Research Software FAIRness Checks with
    [RSFC](https://w3id.org/everse/tools/rsfc).

    Languages: language-independent.
    """

    name = "RSFC"
    id = "https://w3id.org/everse/tools/rsfc"
    version = "0.2.0"
    image_url = f"docker.io/amonterodx/rsfc:{version}"
    indicators = [
        "persistent_and_unique_identifier",
        "requirements_specified",
        "has_releases",
        "software_has_citation",
        "software_has_license",
        "software_has_documentation",
        "descriptive_metadata",
        "versioning_standards_use",
        "version_control_use",
        "has_active_contributors",
        "support_issue_tracking",
        "codemeta_completeness",
        "software_has_tests",
        "repository_workflows",
        "archived_in_software_heritage",
        "has_contribution_guidelines",
        "software_is_containerized",
        "archived_in_scholarly_repository",
        "has_active_communication_channels",
    ]
    supports_local_path = True
    local_mode_unsupported_checks = {
        "RSFC-01-1",
        "RSFC-03-1",
        "RSFC-03-2",
        "RSFC-03-3",
        "RSFC-03-4",
        "RSFC-03-5",
        "RSFC-04-1",
        "RSFC-04-5",
        "RSFC-07-2",
        "RSFC-09-1",
        "RSFC-14-1",
        "RSFC-17-2",
        "RSFC-17-3",
        "RSFC-20-1",
    }
    requires = ["docker"]

    def __init__(self, context):
        self.context = context
        self.executor = DockerExecutor(self.image_url)
        self._cache = {}

    def execute(self, url, commit_hash):
        cache_key = (url, commit_hash)
        if cache_key in self._cache:
            return self._cache[cache_key]

        url = url.removesuffix(".git")

        assessment_filename = "rsfc_assessment.json"
        cached_somef_output_fpath = self.somef_output_path(url, commit_hash)

        with create_workspace(prefix="resqui-rsfc-") as workspace:
            if workspace.is_shared:
                container_workspace = workspace.container_path("/rsfc")
                rsfc_output_dir = os.path.join(workspace.local_path, "rsfc_output")
                generated_somef_fpath = os.path.join(rsfc_output_dir, "somef_assessment.json")

                metadata_local_fpath = os.path.join(workspace.local_path, "somef_output.json")
                metadata_container_fpath = os.path.join(container_workspace, "somef_output.json")
                
                run_args = [
                    "--rm",
                    *workspace.docker_mount_args("/rsfc"),
                    "-w",
                    container_workspace,
                ]
                assessment_fpath = os.path.join(workspace.local_path, "rsfc_output", assessment_filename)
            else:
                # For non-shared workspaces mount the host tmp dir under
                # a fixed container path and set the container working dir
                # to that same path so files the tool writes end up on the
                # host mount where we expect them.
                mount_target = "/rsfc/rsfc_output"
                generated_somef_fpath = os.path.join(workspace.local_path, "somef_assessment.json")

                metadata_local_fpath = os.path.join(workspace.local_path, "somef_output.json")
                metadata_container_fpath = "/rsfc/rsfc_output/somef_output.json"
                run_args = [
                    "--rm",
                    *workspace.docker_mount_args(mount_target),
                    "-w",
                    mount_target,
                ]
                assessment_fpath = os.path.join(workspace.local_path, assessment_filename)

            if self.context.local_path is not None:
                local_project_path = os.path.abspath(self.context.local_path)
                project_container_path = "/rsfc_project"
                # add the project path as a volume to mount
                run_args += ["-v", f"{local_project_path}:{project_container_path}"]
                command = ["--local", project_container_path]
            else:
                command = ["--repo", url]
                # `-b` is a remote-only option and is rejected with --local.
                command += ["-b", commit_hash]

            if os.path.isfile(cached_somef_output_fpath):
                shutil.copyfile(cached_somef_output_fpath, metadata_local_fpath)
                command += ["--metadata", metadata_container_fpath]
            else:
                command += ["-s"]

            if self.context.github_token and self.context.local_path is None:
                # `-t` is a remote-only option and is rejected with --local.
                command += ["-t", self.context.github_token]

            proc = self.executor.run(command, run_args=run_args)

            # RSFC writes the assessment relative to its working directory,
            # which can be the workspace root, an `rsfc_output` directory, or
            # the mounted project directory in local-path mode.
            candidate_paths = []
            if self.context.local_path is not None:
                local_project_path = os.path.abspath(self.context.local_path)
                candidate_paths.extend(
                    [
                        os.path.join(local_project_path, "rsfc_output", assessment_filename),
                        os.path.join(local_project_path, assessment_filename),
                    ]
                )

            candidate_paths.extend(
                [
                    assessment_fpath,
                    os.path.join(workspace.local_path, "rsfc_output", assessment_filename),
                    os.path.join(workspace.local_path, assessment_filename),
                ]
            )

            existing = next((p for p in candidate_paths if os.path.isfile(p)), None)
            if existing is None:
                output = f"{proc.stdout}\n{proc.stderr}"
                if "rate limit exceeded" in output.lower():
                    raise PluginRateLimitError(
                        "RSFC could not run because the GitHub API rate limit "
                        "was reached. Provide a GitHub token to continue."
                    )
                msg = (
                    f"Error: RSFC did not generate the expected assessment file "
                    f"named '{assessment_filename}'.\n"
                    f"stderr:\n{proc.stderr}"
                )
                raise FileNotFoundError(msg)

            with open(existing) as f:
                report = json.load(f)

            if (
                not os.path.isfile(cached_somef_output_fpath)
                and os.path.isfile(generated_somef_fpath)
            ):
                os.makedirs(os.path.dirname(cached_somef_output_fpath), exist_ok=True)
                shutil.copyfile(generated_somef_fpath, cached_somef_output_fpath)
        # New remapping for better management
        checks_by_id = {}

        for check in report.get("checks", []):
            test_id_completo = check.get("test_id", "")
            test_id_corto = test_id_completo.split("/")[-1]

            if test_id_corto:
                checks_by_id[test_id_corto] = check

        report = checks_by_id

        self._cache[cache_key] = report

        return report

    def _skipped_check_result(self, check_id):
        """Helper method to create a CheckResult for a check that is skipped due to local mode limitations."""
        print(f"⚠️  RSFC local mode does not run {check_id}; skipping indicator")
        return CheckResult(
            process="RSFC local mode",
            status_id="schema:FailedActionStatus",
            output="missing",
            evidence=(
                f"RSFC local analysis does not generate check '{check_id}'. The indicator is skipped for local mode."
            ),
            success=False,
        )

    def _missing_check_result(self, check_id):
        """Helper method to create a CheckResult for a missing check in the RSFC report."""
        print(f"⚠️  RSFC did not generate the expected check {check_id}; skipping indicator")
        return CheckResult(
            process="RSFC",
            status_id="schema:FailedActionStatus",
            output="missing",
            evidence=f"RSFC did not generate the expected check with id '{check_id}'. The indicator is skipped.",
            success=False,
        )

    @staticmethod
    def _check_output_result(output) -> bool:
        """Helper method to determine if the check output indicates success for RSFC plugin."""
        return output == "true"

    def _valid_check_result(self, rsfc_check_dict: dict):
        """Helper method to convert a check dictionary from RSFC report into a CheckResult object."""
        success = self._check_output_result(rsfc_check_dict["output"])
        return CheckResult(
            process=rsfc_check_dict["process"],
            status_id=rsfc_check_dict["status"]["@id"],
            output=rsfc_check_dict["output"],
            evidence=rsfc_check_dict["evidence"],
            success=success,
        )

    def _check_result(self, report, check_id) -> CheckResult:
        """Helper common method to check if check has been validated in RSFC output"""
        if (
            self.context.local_path is not None
            and check_id in self.local_mode_unsupported_checks
        ):
            # if requested check is not supported in local mode, return a skipped result
            return self._skipped_check_result(check_id)

        check = report.get(check_id)
        if check is None:
            return self._missing_check_result(check_id)

        return self._valid_check_result(check)

    def requirements_specified(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-13-1")
    def software_id(self, url):
        normalized_url = (
            url.removesuffix(".git")
            .replace("https://github.com/", "")
            .replace("http://github.com/", "")
            .rstrip("/")
        )

        return encode_cache_id(normalized_url)

    def ref_id(self, ref):
        return encode_cache_id(ref)

    def somef_output_path(self, url, commit_hash):
        if not getattr(self.context, "somef_cache_dir", None):
            object.__setattr__(self.context, "somef_cache_dir", tempfile.mkdtemp())

        return os.path.join(
            self.context.somef_cache_dir,
            "somef_outputs",
            self.software_id(url),
            self.ref_id(commit_hash),
            "somef_output.json",
        )

    def archived_in_scholarly_repository(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-08-2")

    def has_releases(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-03-1")

    def has_active_communication_channels(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-05-4")

    def support_issue_tracking(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-20-1")

    def software_has_license(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-15-1")

    def software_has_documentation(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-05-3")

    def has_active_contributors(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-06-2")

    def codemeta_completeness(self, url, branch_hash_or_tag):
        codemeta_process = (
            "RSFC-01-2",
            "RSFC-03-6",
            "RSFC-04-1",
            "RSFC-04-3",
            "RSFC-04-4",
            "RSFC-06-1",
            "RSFC-06-2",
            "RSFC-16-1",
            "RSFC-20-1",
        )
        report = self.execute(url, branch_hash_or_tag)
        checks = [(check_id, report[check_id]) for check_id in codemeta_process if check_id in report]
        codemeta_checks = [(check_id, check) for check_id, check in checks if "codemeta" in check["evidence"].lower()]
        outputs = []
        output = "false"
        for _, check in codemeta_checks:
            outputs.append(check["output"])

        true_count = outputs.count("true")
        total_count = len(outputs)
        percentage = (true_count / total_count) * 100 if total_count > 0 else 0
        if percentage >= 70:
            success = True
            output = "true"
        else:
            success = False
            output = "false"

        passed_check_ids = [
            check_id for check_id, check in codemeta_checks if self._check_output_result(check["output"])
        ]

        process_lines = [f"- {check_id}: {check['output']}" for check_id, check in codemeta_checks]

        process_output = "\n".join(process_lines)
        if not process_output:
            process_output = "- No RSFC processes with CodeMeta evidence were found."

        passed_check_ids = [check_id for check_id, check in codemeta_checks]
        checks_text = ", ".join(passed_check_ids) or "none"

        evidence = (
            f"CodeMeta completeness achieved: {percentage:.2f}% "
            f"({true_count}/{total_count} processes passed).\n\n"
            "CodeMeta test outputs:\n" + process_output
        )
        check = CheckResult(
            process=(
                f"This check runs the tests {checks_text} in search of codemeta "
                "mention in their results. Test descriptions are available in "
                "https://oeg-upm.github.io/rsfc/doc/catalog.html#test"
            ),
            status_id="schema:CompletedActionStatus",
            output=output,
            evidence=evidence,
            success=success,
        )

        return check

    def persistent_and_unique_identifier(self, url, branch_hash_or_tag):
        # Last version (do not erase)
        """report = self.execute(url, branch_hash_or_tag)
        checks = report["checks"]
        check_list = []

        for check in checks:
            if "persistent_and_unique_identifier" in check["assessesIndicator"]["@id"]:
                if check["output"] == "true":
                    success = True
                else:
                    success = False

                check_res = CheckResult(
                    process=check["process"],
                    status_id=check["status"]["@id"],
                    output=check["output"],
                    evidence=check["evidence"],
                    success=success,
                )

                check_list.append(check_res)

        return check_list"""

        report = self.execute(url, branch_hash_or_tag)
        check = report["RSFC-01-1"]
        if check["output"] == "true":
            success = True
        else:
            success = False
        check = CheckResult(
            process=check["process"],
            status_id=check["status"]["@id"],
            output=check["output"],
            evidence=check["evidence"],
            success=success,
        )

    def descriptive_metadata(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-04-4")

    def versioning_standards_use(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-03-6")

    def version_control_use(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-09-1")

    def software_has_tests(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-14-1")

    def software_has_citation(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-18-1")

    def repository_workflows(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-19-1")

    def archived_in_software_heritage(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-08-1")

    def has_contribution_guidelines(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-21-1")

    def software_is_containerized(self, url, branch_hash_or_tag):
        report = self.execute(url, branch_hash_or_tag)
        return self._check_result(report, "RSFC-22-1")
