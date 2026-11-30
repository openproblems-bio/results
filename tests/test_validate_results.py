import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from referencing import Registry

from scripts import validate_results


class ReleaseDiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.root = Path(directory)
        self.add_release("v1.0.0")
        self.add_release("v2.0.0")

    def add_release(self, version):
        release = self.root / "example" / version
        release.mkdir(parents=True)
        for filename in validate_results.PARTS:
            (release / filename).write_text("{}")

    def validate(self):
        # These tests exercise release discovery and file presence without fetching schemas.
        schemas = {name: True for name in validate_results.PARTS.values()}
        output, errors = io.StringIO(), io.StringIO()
        with (
            patch.object(validate_results, "__file__", self.root / "scripts/validate_results.py"),
            patch.object(validate_results, "load_registry", return_value=(Registry(), schemas)),
            redirect_stdout(output),
            redirect_stderr(errors),
        ):
            status = validate_results.main()
        return status, output.getvalue(), errors.getvalue()

    def test_reports_release_without_task_info(self):
        (self.root / "example/v2.0.0/task_info.json").unlink()

        status, output, errors = self.validate()

        self.assertEqual(status, 1)
        self.assertIn("checked example/v1.0.0", output)
        self.assertIn("example/v2.0.0/task_info.json: MISSING", errors)

    def test_accepts_release_without_optional_metric_info(self):
        (self.root / "example/v2.0.0/metric_info.json").unlink()
        misc = self.root / "misc" / "fixtures"
        misc.mkdir(parents=True)
        (misc / "example.json").write_text("{}")

        status, output, errors = self.validate()

        self.assertEqual(status, 0, errors)
        self.assertEqual(
            [line for line in output.splitlines() if line.startswith("checked ")],
            ["checked example/v1.0.0", "checked example/v2.0.0"],
        )
