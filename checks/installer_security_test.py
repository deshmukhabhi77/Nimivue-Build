#!/usr/bin/env python3
"""Static security checks for Nimivue's user-confirmed update/extension install flow."""
from pathlib import Path
import xml.etree.ElementTree as ET
import unittest

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app/src/main"
JAVA = APP / "java/eu/kanade"
ANDROID = "{http://schemas.android.com/apk/res/android}"

class InstallerSecurityTest(unittest.TestCase):
    def test_manifest_does_not_request_silent_updates(self):
        root = ET.parse(APP / "AndroidManifest.xml").getroot()
        permissions = {p.get(ANDROID + "name") for p in root.findall("uses-permission")}
        self.assertNotIn("android.permission.UPDATE_PACKAGES_WITHOUT_USER_ACTION", permissions)
        self.assertIn("android.permission.REQUEST_INSTALL_PACKAGES", permissions)
        self.assertFalse(any("shizuku" in p.get(ANDROID + "name", "").lower() for p in root.findall("application/provider")))
        safe_browsing = next(p for p in root.findall("application/meta-data") if p.get(ANDROID + "name") == "android.webkit.WebView.EnableSafeBrowsing")
        self.assertEqual(safe_browsing.get(ANDROID + "value"), "true")

    def test_both_system_extension_installers_require_confirmation(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            base = JAVA / "tachiyomi/extension" / kind
            system = (base / "installer" / f"PackageInstallerInstaller{cap}.kt").read_text()
            self.assertIn("PackageInstaller.SessionParams.USER_ACTION_REQUIRED", system)
            self.assertNotIn("USER_ACTION_NOT_REQUIRED", system)
            service = (base / "util" / f"{cap}ExtensionInstallService.kt").read_text()
            self.assertNotIn("ShizukuInstaller", service)
            self.assertFalse((base / "installer" / f"ShizukuInstaller{cap}.kt").exists())
        self.assertNotIn("implementation(libs.bundles.shizuku)", (ROOT / "app/build.gradle.kts").read_text())

    def test_legacy_installer_preference_falls_back(self):
        pref = (JAVA / "domain/base/ExtensionInstallerPreference.kt").read_text()
        self.assertIn("it != ExtensionInstaller.SHIZUKU", pref)
        self.assertIn("ExtensionInstaller.SHIZUKU -> return defaultValue()", pref)

    def test_withdrawn_or_changed_ota_is_rejected_at_install(self):
        client = (JAVA / "tachiyomi/data/updater/NimivueBetaUpdateClient.kt").read_text()
        install = client.split("suspend fun install(context: Context, update: NimivueBetaUpdate) {", 1)[1].split("fun installIntent", 1)[0]
        self.assertLess(install.index("check(findVersion(context, update.versionCode) == update)"), install.index("context.startActivity(installIntent(context, file))"))
        self.assertIn("check(verified(context, update, it))", install)

if __name__ == "__main__":
    unittest.main()
