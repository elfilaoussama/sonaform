"""Release discovery and the desktop update lifecycle."""
import json
import os
import platform
from pathlib import Path
from threading import Event, Thread
import sys
from time import time

from PySide6.QtCore import QObject, QSettings, QTimer, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from .runtime import VERSION
from .delivery import RELEASES, version as parse_version, prepare, native, stamp
from PySide6.QtCore import QStandardPaths

PROJECT = "elfilaoussama/sonaform"
BETA = f"https://api.github.com/repos/{PROJECT}/releases?per_page=10"
ENDPOINT = f"https://api.github.com/repos/{PROJECT}/releases/latest"
DAY = 86400
LIMIT = 512 * 1024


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
    return parse_version(value, True)


def installer(version, system, machine):
    if system == "win32" and machine in {"amd64", "x86_64"}:
        return f"Sonaform-{version}-windows-x64-setup.exe"
    if system == "darwin" and machine in {"arm64", "x86_64"}:
        return f"Sonaform-{version}-macos.pkg"
    if system == "linux" and machine in {"amd64", "x86_64"}:
        return f"sonaform_{version}_amd64.deb"
    raise ValueError("Unsupported architecture")


def available(payload, current=VERSION, system=sys.platform, machine=None, beta=False):
    if len(payload) > LIMIT:
        raise ValueError("Oversize response")
    release = json.loads(payload)
    if beta and isinstance(release, list):
        candidates = []
        valid = False
        for item in release:
            try:
                candidate = available(json.dumps(item), current, system, machine, True)
                valid = True
                if candidate:
                    candidates.append(candidate)
            except ValueError:
                continue
        if not valid:
            raise ValueError("No valid releases")
        return max(candidates, key=version_tuple, default="")
    if not isinstance(release, dict) or release.get("draft") is not False:
        raise ValueError("Expected a published stable release")
    tag = release.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v") or release.get("html_url") != f"{RELEASES}/tag/{tag}":
        raise ValueError("Unexpected release")
    version = tag[1:]
    parsed = parse_version(version, beta)
    if release.get("prerelease") is not parsed.is_prerelease:
        raise ValueError("Incorrect release channel")
    if parsed <= version_tuple(current):
        return ""
    arch = (machine or platform.machine()).lower()
    names = {installer(version, system, arch)}
    if system == "darwin":
        names.add(f"Sonaform-{version}-macos-{arch}.dmg")
    assets = release.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Missing files")
    for asset in assets:
        name = asset.get("name") if isinstance(asset, dict) else None
        if (isinstance(name, str) and name in names and asset.get("state") == "uploaded"
                and asset.get("browser_download_url") == f"{RELEASES}/download/{tag}/{name}"
                and type(asset.get("size")) is int and asset["size"] > 0):
            return version
    raise ValueError("Missing installer")


class Updates(QObject):
    # None means unavailable, an empty string means current, otherwise a stable version.
    completed = Signal(object, bool)
    changed = Signal()
    transferred = Signal(object, str)
    progress = Signal(int, int)

    def __init__(self, parent, settings=None):
        super().__init__(parent)
        self.settings = settings if settings is not None else QSettings("Sonaform", "Updates")
        self.network = QNetworkAccessManager(self)
        self.network.finished.connect(self._finished)
        self.pending = None
        self.manual = False
        self.cached = self.settings.value("available", "", type=str)
        self.enabled = native() and not managed_install()
        self.phase = "current" if self.settings.value("checked", 0, type=int) and not self.cached else "idle"
        self.target = ""
        self.message = ""
        self.ready = None
        self.amount = (0, 0)
        self.cancel = Event()
        self.transferred.connect(self._received)
        self.progress.connect(self._progress)
        self.completed.connect(self._result)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.setInterval(60 * 60 * 1000)
        self.deadline = QTimer(self)
        self.deadline.setSingleShot(True)
        self.deadline.timeout.connect(self._abort)

    def start(self):
        self.timer.start()
        if self.settings.value("staged") == VERSION:
            self.settings.remove("staged")
        if self.cached and (self.automatic() or self.settings.value("staged") == self.cached):
            try:
                if parse_version(self.cached, self.beta()) > version_tuple(VERSION):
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
        if self.phase in {"loading", "verifying", "ready", "installing"} or managed_install():
            return
        if self.pending is not None:
            self.manual |= manual
            return
        now = int(time())
        last = self.settings.value("lastAttempt", 0, type=int)
        if not manual and (not self.automatic() or 0 <= now - last < DAY):
            return
        self.manual = manual
        self.settings.setValue("lastAttempt", now)
        self.phase = "checking"
        self.message = ""
        self.changed.emit()
        self.endpoint = BETA if self.beta() else ENDPOINT
        request = QNetworkRequest(QUrl(self.endpoint))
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
        if (reply.error() == QNetworkReply.NoError and reply.url() == QUrl(self.endpoint)
                and reply.attribute(QNetworkRequest.HttpStatusCodeAttribute) == 200):
            try:
                raw = bytes(reply.readAll())
                result = available(raw, beta=self.beta())
                releases = json.loads(raw)
                for item in releases if isinstance(releases, list) else [releases]:
                    if isinstance(item, dict) and item.get("tag_name") == "v" + result:
                        self.settings.setValue("notes", str(item.get("body") or "")[:4000])
                        break
                self.settings.setValue("checked", int(time()))
            except (ValueError, RecursionError):
                pass
        if result is not None:
            self.settings.setValue("available", result)
        self.completed.emit(result, self.manual)

    def beta(self):
        return self.settings.value("beta", False, type=bool)

    def switch_channel(self, beta):
        if self.pending or self.phase in {"loading", "verifying", "installing"}:
            return
        self.ready = None
        self.phase = "idle"
        self.target = self.cached = ""
        self.settings.setValue("beta", beta)
        for key in ("checked", "available", "notes", "staged"):
            self.settings.remove(key)
        self.completed.emit("", False)
        self.check(True)

    def _result(self, target, manual):
        if target is None:
            self.phase = "offline"
            self.message = "Couldn’t check. You can keep working offline."
        else:
            self.cached = self.target = target
            self.phase = "available" if target else "current"
            self.message = ""
            if target and self.enabled and (
                    self.settings.value("staged") == target or
                    (self.automatic() and self.settings.value("download", False, type=bool))):
                self.download()
        self.changed.emit()

    def _progress(self, done, total):
        self.amount = done, total
        self.phase = "loading" if total else "verifying"
        self.changed.emit()

    def download(self):
        if (not self.enabled or not self.target or self.pending
                or self.phase not in {"available", "paused", "error", "offline"}):
            return
        self.cancel.clear()
        self.phase, self.message, self.amount = "loading", "", (0, 0)
        self.changed.emit()
        root = Path(QStandardPaths.writableLocation(QStandardPaths.GenericCacheLocation)) / "Sonaform"
        target, beta = self.target, self.beta()

        def transfer():
            try:
                result = prepare(root / "updates" / target, target, beta,
                                 self.progress.emit, self.cancel.is_set)
                self.transferred.emit(result, "")
            except InterruptedError:
                self.transferred.emit(None, "Paused. Resume when you’re ready.")
            except OSError:
                self.transferred.emit(None, "Check your connection and free space, then resume.")
            except Exception:
                self.transferred.emit(None, "Couldn’t verify this update. Nothing was installed.")

        Thread(target=transfer, daemon=True).start()

    def _received(self, result, message):
        self.ready, self.message = result, message
        if result is not None:
            self.phase = "ready"
            self.settings.setValue("staged", self.target)
            self.settings.sync()
        else:
            self.phase = "paused" if self.cancel.is_set() else "error"
            self.settings.remove("staged")
        self.changed.emit()

    def apply(self, restart):
        if not self.ready or self.phase != "ready":
            return False
        try:
            path, fingerprint, pair = self.ready
            if stamp(path) != fingerprint:
                raise ValueError("Package changed")
            if sys.platform == "linux":
                # Use the desktop package installer and its normal authentication prompt.
                from PySide6.QtGui import QDesktopServices
                if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                    raise OSError()
            else:
                manager, info = pair
                manager.wait_exit_then_apply_updates(info, silent=True, restart=restart,
                                                     restart_args=[])
        except Exception:
            self.phase = "error"
            self.ready = None
            self.settings.remove("staged")
            self.message = "Couldn’t start the installer. Close other copies and try again."
            self.changed.emit()
            return False
        self.phase = "installing"
        self.settings.remove("staged")
        self.settings.remove("available")
        self.settings.remove("lastAttempt")
        self.settings.sync()
        return True
