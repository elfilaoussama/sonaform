"""Read stable release metadata only. The user's browser handles downloads."""
import json
import os
import platform
import re
import sys
from time import time

from PySide6.QtCore import QObject, QSettings, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from .runtime import VERSION

PROJECT = "elfilaoussama/sonaform"
RELEASES = f"https://github.com/{PROJECT}/releases"
ENDPOINT = f"https://api.github.com/repos/{PROJECT}/releases/latest"
DAY = 86400
LIMIT = 256 * 1024


def managed_install():
    if os.environ.get("FLATPAK_ID"):
        return "your Flatpak software manager"
    if sys.platform == "win32":
        import ctypes
        length = ctypes.c_uint()
        # A packaged Windows process has a non-empty package full name.
        ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
        if length.value:
            return "Microsoft Store"
    return None


def version_tuple(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", value):
        raise ValueError("Invalid stable version")
    return tuple(map(int, value.split(".")))


def installer(version, system, machine):
    if system == "win32" and machine in {"amd64", "x86_64"}:
        return f"Sonaform-{version}-windows-x64-setup.exe"
    if system == "darwin" and machine in {"arm64", "x86_64"}:
        return f"Sonaform-{version}-macos-{machine}.dmg"
    if system == "linux" and machine in {"amd64", "x86_64"}:
        return f"sonaform_{version}_amd64.deb"
    raise ValueError("Unsupported architecture")


def available(payload, current=VERSION, system=sys.platform, machine=None):
    if len(payload) > LIMIT:
        raise ValueError("Oversize response")
    release = json.loads(payload)
    if not isinstance(release, dict) or release.get("draft") is not False or release.get("prerelease") is not False:
        raise ValueError("Expected a published stable release")
    tag = release.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v") or release.get("html_url") != f"{RELEASES}/tag/{tag}":
        raise ValueError("Unexpected release")
    version = tag[1:]
    if version_tuple(version) <= version_tuple(current):
        return ""
    name = installer(version, system, (machine or platform.machine()).lower())
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Missing files")
    for asset in assets:
        if (isinstance(asset, dict) and asset.get("name") == name and asset.get("state") == "uploaded"
                and asset.get("browser_download_url") == f"{RELEASES}/download/{tag}/{name}"
                and type(asset.get("size")) is int and asset["size"] > 0):
            return version
    raise ValueError("Missing installer")


class Updates(QObject):
    # None means unavailable, an empty string means current, otherwise a stable version.
    completed = Signal(object, bool)

    def __init__(self, parent, settings=None):
        super().__init__(parent)
        self.settings = settings if settings is not None else QSettings("Sonaform", "Updates")
        self.network = QNetworkAccessManager(self)
        self.network.finished.connect(self._finished)
        self.pending = None
        self.manual = False
        self.cached = self.settings.value('available', '', type=str)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.setInterval(60 * 60 * 1000)
        self.deadline = QTimer(self)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self._abort)

    def start(self):
        self.timer.start()
        if self.automatic() and self.cached:
            try:
                if version_tuple(self.cached) > version_tuple(VERSION):
                    self.completed.emit(self.cached, False)
            except ValueError:
                pass
        QTimer.singleShot(4000, self, self.check)

    def automatic(self):
        return self.settings.value("daily", True, type=bool)

    def set_automatic(self, enabled):
        self.settings.setValue("daily", enabled)
        if enabled:
            self.check()
        elif not self.manual:
            self._abort()

    def _abort(self):
        if self.pending is not None:
            self.pending.abort()

    def check(self, manual=False):
        if self.pending is not None:
            self.manual |= manual
            return
        now = int(time())
        last = self.settings.value("lastAttempt", 0, type=int)
        if not manual and (not self.automatic() or 0 <= now - last < DAY):
            return
        self.manual = manual
        self.settings.setValue("lastAttempt", now)
        request = QNetworkRequest(QUrl(ENDPOINT))
        request.setAttribute(QNetworkRequest.RedirectPolicyAttribute, QNetworkRequest.ManualRedirectPolicy)
        request.setRawHeader(b"Accept", b"application/vnd.github+json")
        request.setRawHeader(b"User-Agent", b"Sonaform-Update-Check")
        self.pending = self.network.get(request)
        self.pending.setReadBufferSize(LIMIT + 1)
        self.pending.readyRead.connect(self._limit)
        self.deadline.start(10000)

    def _limit(self):
        if self.pending is not None and self.pending.bytesAvailable() > LIMIT:
            self._abort()

    def _finished(self, reply):
        reply.deleteLater()
        if reply is not self.pending:
            return
        self.deadline.stop()
        self.pending = None
        result = None
        if (reply.error() == QNetworkReply.NoError and reply.url() == QUrl(ENDPOINT)
                and reply.attribute(QNetworkRequest.HttpStatusCodeAttribute) == 200):
            try:
                result = available(bytes(reply.readAll()))
            except (ValueError, RecursionError):
                pass
        if result is not None:
            self.settings.setValue("available", result)
        self.completed.emit(result, self.manual)
