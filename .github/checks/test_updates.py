import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock

from PySide6.QtCore import QSettings, QUrl, QByteArray
from PySide6.QtNetwork import QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QApplication

from sona.updates import Updates, ENDPOINT, RELEASES, available, LIMIT, installer, DAY
from sona.__main__ import Window


def sample(version="1.10.0", system="linux", machine="x86_64"):
    name = installer(version, system, machine)
    return dict(tag_name=f"v{version}", html_url=f"{RELEASES}/tag/v{version}",
                draft=False, prerelease=False, assets=[dict(name=name, state="uploaded",
                size=200, browser_download_url=f"{RELEASES}/download/v{version}/{name}")])


def result(data):
    return available(json.dumps(data).encode(), "1.9.9", "linux", "x86_64")


class UpdateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.settings = QSettings(str(Path(directory.name) / "test.ini"), QSettings.IniFormat)
        self.u = Updates(None, self.settings)
        self.u.network = Mock()
        self.reply = self.u.network.get.return_value
        self.reply.url.return_value = QUrl(ENDPOINT)
        self.reply.error.return_value = QNetworkReply.NoError
        self.reply.attribute.return_value = 200
        self.reply.readAll.return_value = QByteArray(json.dumps(sample()).encode())
        self.listener = Mock()
        self.u.completed.connect(self.listener)

    def test_numeric_comparison_and_platforms(self):
        for os_name, machine in [("win32", "AMD64"), ("darwin", "arm64"),
                                 ("darwin", "x86_64"), ("linux", "x86_64")]:
            data = json.dumps(sample(system=os_name, machine=machine.lower())).encode()
            self.assertEqual(available(data, "1.9.9", os_name, machine), "1.10.0")
        for v in ["1.9.9", "1.9.2", "0.99.1"]:
            self.assertEqual(result(sample(v)), "")

    def test_untrusted_release_never_used(self):
        for change in [dict(prerelease=True), dict(draft=True), dict(assets=[]),
                       dict(html_url="https://example.org"), dict(tag_name="v2.0.0-rc1",
                       html_url=RELEASES + "/tag/v2.0.0-rc1")]:
            with self.assertRaises(ValueError):
                result({**sample(), **change})
        data = sample()
        data["assets"][0]["browser_download_url"] = "https://example.org/file"
        with self.assertRaises(ValueError):
            result(data)
        for payload in [b"null", b"[", b" " * (LIMIT + 1)]:
            with self.assertRaises(ValueError):
                available(payload)

    def test_privacy_cadence_and_manual_check(self):
        self.u.set_automatic(False)
        self.u.check()
        self.u.network.get.assert_not_called()
        self.u.check(True)
        request = self.u.network.get.call_args.args[0]
        self.assertEqual(request.url(), QUrl(ENDPOINT))
        self.assertEqual(request.attribute(QNetworkRequest.RedirectPolicyAttribute),
                         QNetworkRequest.ManualRedirectPolicy)
        self.u._finished(self.reply)
        self.u.set_automatic(True)
        self.u.check()
        self.u.network.get.assert_called_once()
        with patch("sona.updates.time", return_value=int(self.settings.value("lastAttempt")) + DAY):
            self.u.check()
            self.assertEqual(self.u.network.get.call_count, 2)
        self.u.set_automatic(False)
        self.reply.abort.assert_called_once()

    def test_offline_or_malformed_is_quiet(self):
        for code in (403, 404, 500, 200):
            self.reply.attribute.return_value = code
            self.reply.readAll.return_value = QByteArray(b"invalid")
            self.settings.clear()
            self.u.check()
            self.u._finished(self.reply)
            self.listener.assert_called_with(None, False)
        self.u.check(True)
        self.reply.error.return_value = QNetworkReply.TimeoutError
        self.u._finished(self.reply)
        self.listener.assert_called_with(None, True)

    def test_overlapping_manual_request(self):
        self.u.check()
        self.u.check(True)
        self.u.network.get.assert_called_once()
        self.reply.readAll.return_value = QByteArray(json.dumps(sample("0.0.1")).encode())
        self.u._finished(self.reply)
        self.listener.assert_called_once_with("", True)

    def test_background_notification_preserves_work(self):
        w = Window()
        w.dirty = True
        with patch.object(w, "view_update") as prompt:
            w.update_result("1.10.0", False)
            self.assertTrue(w.dirty)
            self.assertEqual(w.update_button.text(), "Update")
            prompt.assert_not_called()
            w.update_result("1.10.0", True)
            prompt.assert_not_called()
        w.dirty = False
        w.close()
