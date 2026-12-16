"""Offline update, publication trust and work-preservation checks."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from time import time
import unittest
from unittest.mock import Mock, patch

from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from sona import delivery as d
from sona.__main__ import Window
from sona.updates import available, RELEASES, installer, Updates


class DeliveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.key = SigningKey.generate()
        self.target = "2.0.0"
        self.body = b"sample update payload"
        self.asset = dict(PackageId=d.PACKAGE, Version=self.target, Type="Full",
                          Size=len(self.body), SHA256=hashlib.sha256(self.body).hexdigest(),
                          FileName="SonaformDesktop-2.0.0-full.nupkg")
        self.settings = QSettings(str(self.folder / "private.ini"), QSettings.IniFormat)
        self.u = Updates(None, self.settings)

    def signed(self, **kw):
        data = dict(channel=d.channel(), version=self.target, assets=[self.asset],
                    issued=time(), expires=time()+500)
        data.update(kw)
        return d.canonical(dict(release=data, signature=self.key.sign(d.canonical(data)).signature.hex()))

    def test_trust_anchor_and_mutation(self):
        raw = self.signed()
        with self.assertRaises(BadSignatureError):
            d.authenticate(raw, self.target)
        with patch.object(d, "PUBLIC_KEY", self.key.verify_key.encode().hex()):
            self.assertEqual(d.authenticate(raw, self.target)["assets"], [self.asset])
            with self.assertRaises(BadSignatureError):
                d.authenticate(raw.replace(b"Desktop", b"Server"), self.target)

    def test_no_expired_cross_platform_or_downgrade(self):
        with patch.object(d, "PUBLIC_KEY", self.key.verify_key.encode().hex()):
            for raw in [self.signed(expires=0), self.signed(channel="other"), self.signed(version="3.0.0"),
                        self.signed(assets=[{**self.asset, "FileName": "../escape.nupkg"}])]:
                with self.assertRaises(ValueError):
                    d.authenticate(raw, self.target)
            for installed in ["2.0.0", "2.0.1", "2.1.0-beta.2"]:
                with self.assertRaises(ValueError):
                    d.authenticate(self.signed(), self.target, installed)

    def test_beta_opt_in_and_numeric_order(self):
        def release(v):
            name = installer(v, "win32", "x86_64")
            return dict(tag_name="v"+v, html_url=RELEASES+"/tag/v"+v, draft=False,
                        prerelease="-beta" in v, assets=[dict(name=name, state="uploaded", size=99,
                        browser_download_url=RELEASES+f"/download/v{v}/{name}")])
        rows = [release(v) for v in ["2.0.0-beta.2", "2.0.0-beta.10", "1.9.9"]]
        with self.assertRaises(ValueError):
            available(json.dumps(rows[0]), "1.2.0", "win32", "amd64")
        self.assertEqual(available(json.dumps(rows), "1.2.0", "win32", "amd64", True), "2.0.0-beta.10")
        self.assertEqual(available(json.dumps(release("2.0.0")), "2.0.0-beta.10", "win32", "amd64"), "2.0.0")

    def test_redirect_allowlist(self):
        with patch.object(d.requests, "get") as get:
            get.return_value.is_redirect = True
            get.return_value.headers = {"Location": "https://github.com.example.org/file"}
            with self.assertRaises(ValueError):
                d.connect(RELEASES + "/download/v2.0.0/test")
            get.assert_called_once()

    def transfer(self, body, offset=0, cancel=False):
        with patch.object(d, "connect") as connect:
            response = connect.return_value.__enter__.return_value
            response.status_code = 206 if offset else 200
            response.headers = {"Content-Range": f"bytes {offset}-{len(self.body)-1}/{len(self.body)}"}
            response.iter_content.return_value = [body]
            path = d.receive(self.folder, self.target, self.asset, Mock(), lambda: cancel)
            self.assertEqual(connect.call_args.args[-1], offset)
            return path

    def test_short_download_resumes_at_verified_boundary(self):
        with self.assertRaises(OSError):
            self.transfer(self.body[:7])
        self.assertEqual(self.transfer(self.body[7:], 7).read_bytes(), self.body)

    def test_pause_and_reject_damaged_or_oversized_content(self):
        with self.assertRaises(InterruptedError):
            self.transfer(self.body, cancel=True)
        for payload in [b"x" * len(self.body), self.body + b"extra"]:
            with self.assertRaises(ValueError):
                self.transfer(payload)
        self.assertFalse((self.folder / self.asset["FileName"]).exists())

    def test_staged_file_changed_after_check(self):
        path = self.folder / "file"
        path.write_bytes(self.body)
        manager = Mock()
        self.u._received((path, d.stamp(path), (manager, Mock())), "")
        path.write_bytes(b"changed")
        self.assertFalse(self.u.apply(True))
        self.assertEqual(self.u.phase, "error")
        manager.wait_exit_then_apply_updates.assert_not_called()

    def test_background_download_requires_opt_in(self):
        self.u.enabled = True
        with patch.object(self.u, "download") as download:
            self.u._result(self.target, False)
            download.assert_not_called()
            self.settings.setValue("download", True)
            self.u._result(self.target, False)
            download.assert_called_once()
            self.u.set_automatic(False)
            self.u._result(self.target, True)
            download.assert_called_once()

    def test_unsaved_work_and_jobs_prevent_restart(self):
        window = Window()
        window.updates.settings = self.settings
        window.updates.enabled = True
        window.view_update()
        with patch("sona.__main__.QMessageBox.information"), patch.object(window.updates, "apply") as apply:
            window.dirty = True
            window.restart_for_update()
            window.dirty = False
            window.job = Mock()
            window.restart_for_update()
            window.job = None
            apply.assert_not_called()
        window.close()

    def test_exit_requires_opt_in_and_clean_work(self):
        for enabled, dirty in [(False, False), (True, True), (True, False)]:
            window = Window()
            window.updates.settings = self.settings
            window.updates.phase = "ready"
            self.settings.setValue("onExit", enabled)
            window.dirty = dirty
            with patch.object(window, "discard", return_value=True), patch.object(window.updates, "apply") as apply:
                window.close()
                self.assertEqual(apply.called, enabled and not dirty and sys.platform != "linux")
