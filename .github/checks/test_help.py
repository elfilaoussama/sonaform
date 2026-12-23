"""Exercise the desktop Help menu without making any network requests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel

from sona.__main__ import Window
from sona.update_panel import Switch, highlights


class HelpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Window()
        self.u = self.w.updates
        self.u.settings = QSettings(str(Path(tmp.name) / "preferences.ini"), QSettings.IniFormat)
        self.u.enabled = True
        self.w.managed = None
        self.menu = self.w.help_button.menu()
        self.addCleanup(self.w.close)
        self.w.show()
        self.w.activateWindow()
        self.app.processEvents()

    def test_menu_layout_and_keyboard_navigation(self):
        self.w.resize(414, 480)
        self.app.processEvents()
        self.menu.popup(self.w.help_button.mapToGlobal(self.w.help_button.rect().bottomLeft()))
        self.app.processEvents()
        self.assertTrue(self.menu.isVisible())
        self.assertGreaterEqual(self.menu.x(), self.w.screen().availableGeometry().left())
        self.assertEqual(len([a for a in self.menu.actions() if not a.isSeparator()]), 5)
        QTest.keyClick(self.menu, Qt.Key_Down)
        self.assertIsNotNone(self.menu.activeAction())
        QTest.keyClick(self.menu, Qt.Key_Escape)
        self.assertFalse(self.menu.isVisible())

    def test_darija_notices(self):
        from PySide6.QtWidgets import QComboBox, QDialog, QPlainTextEdit
        with patch.object(QDialog, "exec", return_value=0):
            self.menu.licenses(self.w)
        dialog = self.w.findChildren(QDialog)[-1]
        picker = dialog.findChild(QComboBox)
        body = dialog.findChild(QPlainTextEdit)
        for filename, phrase in [("Darija.txt", "fihrIA lab"),
                                 ("fihrIA-Apache-2.0.txt", "Apache License"),
                                 ("llama.cpp-MIT.txt", "ggml authors")]:
            self.assertGreaterEqual(picker.findText(filename), 0)
            picker.setCurrentText(filename)
            self.assertIn(phrase, body.toPlainText())

    def test_help_shortcuts(self):
        with patch.object(self.menu, "page") as page:
            QTest.keyClick(self.w, Qt.Key_F1)
            self.assertEqual(page.call_args.args[0], "Getting started")
            QTest.keyClick(self.w, Qt.Key_Slash, Qt.ControlModifier)
            self.assertEqual(page.call_args.args[0], "Keyboard shortcuts")

    def test_manual_check_and_pause(self):
        with patch.object(self.u, "check") as check:
            self.menu.update_action.trigger()
            check.assert_called_once_with(True)
            self.assertTrue(self.w.update_panel.isVisible())
            self.u.phase = "paused"
            self.menu.prepare()
            self.menu.update_action.trigger()
            check.assert_called_once()

    def test_store_updates_stay_managed(self):
        self.w.managed = "Microsoft Store"
        self.w.update_badge()
        self.assertFalse(self.w.update_button.isVisible())
        with patch.object(self.u, "check") as check:
            self.menu.prepare()
            self.menu.update_action.trigger()
            check.assert_not_called()
        self.assertIn("Microsoft Store", self.w.update_panel.message.text())
        self.assertFalse(self.w.update_panel.action.isVisible())
        self.assertFalse(self.w.update_panel.findChildren(Switch))

    def test_plain_language_and_preferences(self):
        with patch.object(self.u, "check"):
            self.w.view_update()
            panel = self.w.update_panel
            labels = " ".join(w.text() for w in panel.findChildren(QLabel))
            self.assertNotIn("github", labels.lower())
            switches = {s.accessibleName(): s for s in panel.findChildren(Switch)}
            daily = switches["Check for updates automatically"]
            download = switches["Download updates automatically"]
            self.assertTrue(daily.isChecked())
            self.assertFalse(download.isChecked())
            daily.click()
            self.assertFalse(download.isEnabled())
            self.assertFalse(self.u.automatic())
            daily.click()
            download.click()
            self.assertTrue(self.u.settings.value("download", False, type=bool))

    def test_release_highlights_hide_download_instructions(self):
        notes = ("## What’s new in 2.0.0\n\n**Faster exports.**\n\n### Download Sonaform\n"
                 "[Installer](https://github.com/example/app)\nChecksums")
        self.assertEqual(highlights(notes), "Faster exports.")
