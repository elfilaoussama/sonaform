"""Offline checks for the combined Mac installer. Native builds also query Installer."""
from pathlib import Path
import plistlib
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication
from PySide6.QtQml import QJSEngine
from PySide6.QtWidgets import QApplication


class MacInstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QApplication([])
        cls.script = runpy.run_path("packaging/mac_installer.py")

    def test_installer_selects_exactly_one_native_package(self):
        doc = self.script["distribution"]()
        self.assertEqual(doc.find("options").get("customize"), "never")
        self.assertEqual(doc.find("options").get("hostArchitectures"), "arm64,x86_64")
        self.assertEqual(doc.find(".//os-version").get("min"), "14.0")
        packages = {item.get("id"): item.text for item in doc.findall("pkg-ref")}
        for machine in ("arm64", "x86_64", "unknown"):
            engine = QJSEngine()
            engine.globalObject().setProperty("machine", machine)
            engine.evaluate("var system = {sysctl: key => key === 'hw.machine' ? machine : null}")
            chosen = []
            for choice in doc.findall("choice"):
                self.assertEqual(choice.get("visible"), "false")
                result = engine.evaluate(choice.get("selected"))
                self.assertTrue(result.isBool())
                if result.toBool():
                    chosen.append(packages[choice.find("pkg-ref").get("id")])
            self.assertEqual(chosen, [] if machine == "unknown" else [machine + ".pkg"])

    def test_assembly_checks_native_selection_before_saving(self):
        assemble = self.script["assemble"]
        with TemporaryDirectory() as temp, patch("sys.platform", "darwin"), \
                patch("platform.machine", return_value="arm64"), \
                patch.dict(assemble.__globals__, component=lambda *args: None), \
                patch("subprocess.run") as build, patch("subprocess.check_output") as check:
            folder = Path(temp)
            build.side_effect = lambda cmd, check: cmd[-1].write_bytes(b"test installer")
            def choices(names):
                return plistlib.dumps([dict(choiceAttribute="selected", choiceIdentifier=arch,
                                            attributeSetting=int(arch in names))
                                       for arch in ("arm64", "x86_64")])
            for bad in ([], ["x86_64"], ["arm64", "x86_64"]):
                check.return_value = choices(bad)
                with self.assertRaises(ValueError):
                    assemble(folder, folder)
                self.assertFalse(list(folder.glob("*.pkg")))
            check.return_value = choices(["arm64"])
            result = assemble(folder, folder)
            self.assertEqual(result.name, f"Sonaform-{self.script['VERSION']}-macos.pkg")
            self.assertIn(self.script["digest"](result), result.with_suffix(".pkg.sha256").read_text())

    def test_reject_wrong_archive_before_unpacking(self):
        with TemporaryDirectory() as temp, patch("subprocess.run") as run:
            folder = Path(temp)
            archive = folder / f"Sonaform-{self.script['VERSION']}-arm64.zip"
            archive.write_bytes(b"wrong")
            archive.with_suffix(".zip.sha256").write_text("incorrect")
            with self.assertRaises(ValueError):
                self.script["component"](folder, folder, "arm64")
            run.assert_not_called()
