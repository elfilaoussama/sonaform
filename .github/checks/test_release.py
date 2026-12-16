"""Exercise local draft safeguards without network access."""
import runpy
import unittest
from unittest.mock import Mock, patch

from sona.runtime import VERSION


class DraftTests(unittest.TestCase):
    def setUp(self):
        m = runpy.run_path(".github/prepare-draft.py")
        self.prepare = m["prepare"]
        self.stage = m["stage"]
        self.sha = "a" * 40
        self.draft = dict(id=51, draft=True, tag_name="v" + VERSION, assets=[],
                          target_commitish=self.sha, html_url="https://example.org/review")

    def test_draft_only(self):
        req = Mock(side_effect=[{"tag_name": "v0.0.1"}, {"sha": self.sha}, [], [], self.draft])
        with patch.dict(self.prepare.__globals__, api=req):
            self.assertEqual(self.prepare(VERSION, self.sha), self.draft)
        path, body = req.call_args.args
        self.assertEqual(path, "releases")
        for key in ("draft", "tag_name", "target_commitish"):
            self.assertEqual(body[key], self.draft[key])
        self.assertIn("windows-x64-setup.exe", body["body"])

    def test_never_retarget_or_republish(self):
        for draft, tags in [({**self.draft, "draft": False}, []),
                            ({**self.draft, "target_commitish": "other"}, []),
                            (self.draft, [{"ref": "refs/tags/v" + VERSION}])]:
            req = Mock(side_effect=[{"tag_name": "v0.0.1"}, {"sha": self.sha}, tags, [draft]])
            with patch.dict(self.prepare.__globals__, api=req), self.assertRaises(ValueError):
                self.prepare(VERSION, self.sha)
            self.assertTrue(all(len(c.args) == 1 for c in req.call_args_list))

    def test_skip_unchanged_version(self):
        req = Mock(return_value={"tag_name": "v" + VERSION})
        with patch.dict(self.prepare.__globals__, api=req), self.assertRaises(ValueError):
            self.prepare(VERSION, self.sha)
        req.assert_called_once_with("releases/latest")

    def test_stop_upload_if_approved_early(self):
        req = Mock(return_value={**self.draft, "draft": False})
        with patch.dict(self.stage.__globals__, api=req), self.assertRaises(ValueError):
            self.stage(None, self.draft, {"Release": "0123"})
