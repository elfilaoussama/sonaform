"""Exercise draft automation without credentials, network or a release."""
import base64
import json
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sona.runtime import VERSION


class DraftTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.env = dict(GITHUB_REPOSITORY="example/project", GITHUB_SHA="a" * 40,
                        GITHUB_EVENT_NAME="push", GITHUB_REF="refs/heads/main",
                        MODE="draft", BEFORE="b" * 40, GITHUB_ENV=tmp.name + "/env",
                        GITHUB_OUTPUT=tmp.name + "/output", GITHUB_STEP_SUMMARY=tmp.name + "/summary")
        self.main = runpy.run_path(".github/prepare-draft.py")["main"]
        self.draft = dict(id=51, draft=True, tag_name="v" + VERSION,
                          target_commitish=self.env["GITHUB_SHA"], html_url="https://example.org/review")

    def test_draft_only(self):
        def api(cmd, input):
            if input is None:
                return "[]"
            self.assertEqual(cmd[2:], ["repos/example/project/releases", "--method", "POST", "--input", "-"])
            obj = json.loads(input)
            for key in ("draft", "tag_name", "target_commitish"):
                self.assertEqual(obj[key], self.draft[key])
            self.assertIn("windows-x64-setup.exe", obj["body"])
            return json.dumps(self.draft)
        with patch.dict(os.environ, self.env), patch("subprocess.check_output", side_effect=api) as gh:
            self.main()
            self.assertEqual(gh.call_count, 3)
            self.assertEqual(Path(self.env["GITHUB_ENV"]).read_text().strip(), "DRAFT_ID=51")

    def test_never_retarget_or_republish(self):
        for draft, tags in [({**self.draft, "draft": False}, []),
                            ({**self.draft, "target_commitish": "other"}, []),
                            (self.draft, [{"ref": "refs/tags/v" + VERSION}])]:
            with patch.dict(os.environ, self.env), patch("subprocess.check_output",
                    side_effect=[json.dumps([draft]), json.dumps(tags)]) as gh:
                with self.assertRaises(ValueError):
                    self.main()
                self.assertEqual(gh.call_count, 2)

    def test_skip_unchanged_version(self):
        old = base64.b64encode(Path("sona/runtime.py").read_bytes()).decode()
        with patch.dict(os.environ, {**self.env, "MODE": "plan"}), patch("subprocess.check_output",
                return_value=json.dumps({"content": old})) as gh:
            self.main()
            gh.assert_called_once()
            self.assertFalse(Path(self.env["GITHUB_OUTPUT"]).exists())
