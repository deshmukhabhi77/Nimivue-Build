#!/usr/bin/env python3
"""Check test-only package, storage and OTA isolation before packaging."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv.pop(1)).resolve()
MAIN = ROOT / "app/src/main"
JAVA = MAIN / "java/eu/kanade"


class DevicePhase7Test(unittest.TestCase):
    def test_exact_patch_scope(self):
        manifest = json.loads((Path(__file__).resolve().parents[1] / "overlay/device-phase7-manifest.json").read_text())
        changed = set(subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD^", "HEAD"], cwd=ROOT, text=True,
        ).splitlines())
        self.assertEqual(set(manifest), changed)
        self.assertEqual(6, len(changed))

    def test_distinct_non_debuggable_preview_package(self):
        gradle = (ROOT / "app/build.gradle.kts").read_text()
        self.assertIn('applicationId = "com.dhiyugata.nimivue"', gradle)
        self.assertIn('deviceTest -> ".phase7"', gradle)
        self.assertIn('labOptimized -> ".beta"', gradle)
        self.assertIn('isDebuggable = false', gradle)
        self.assertIn('buildConfigField("boolean", "NIMIVUE_DEVICE_TEST", "false")', gradle)
        self.assertIn('buildConfigField("boolean", "NIMIVUE_DEVICE_TEST", deviceTest.toString())', gradle)
        self.assertIn('deviceTest -> "@string/nimivue_device_test_name"', gradle)
        self.assertIn('!deviceTest || continuityRc && !fastUiBuild', gradle)
        label = ET.parse(ROOT / "app/src/debug/res/values/lab_brand.xml").getroot()
        self.assertEqual("Nimivue Test", label.find("string[@name='nimivue_device_test_name']").text)

    def test_storage_isolation_is_opt_in(self):
        provider = (ROOT / "core/common/src/main/java/tachiyomi/core/common/storage/AndroidStorageFolderProvider.kt").read_text()
        self.assertIn("private val isolated: Boolean = false", provider)
        self.assertIn('File(context.getExternalFilesDir(null) ?: context.filesDir, "test-storage")', provider)
        self.assertIn("Environment.getExternalStorageDirectory()", provider)
        module = (JAVA / "tachiyomi/di/AppModule.kt").read_text()
        self.assertIn("AndroidStorageFolderProvider(app, isolated = BuildConfig.NIMIVUE_DEVICE_TEST)", module)

    def test_ota_screen_cannot_contact_release_channel_in_test_build(self):
        screen = (JAVA / "presentation/more/settings/screen/about/NimivueUpdatesScreen.kt").read_text()
        test_branch = screen.split("if (BuildConfig.NIMIVUE_DEVICE_TEST)", 1)[1].split("if (NimivueBetaUpdateClient.enabled)", 1)[0]
        self.assertIn("nimivue_device_test_updates_disabled", test_branch)
        self.assertIn("return", test_branch)
        self.assertNotIn("NimivueReleaseChecker.", test_branch)
        updater = (JAVA / "tachiyomi/data/updater/NimivueBetaUpdateClient.kt").read_text()
        self.assertIn("BuildConfig.APPLICATION_ID == NimivueBetaUpdatePolicy.PACKAGE_NAME && !BuildConfig.DEBUG", updater)
        policy = (JAVA / "tachiyomi/data/updater/NimivueBetaUpdatePolicy.kt").read_text()
        self.assertIn('PACKAGE_NAME = "com.dhiyugata.nimivue.beta"', policy)

    def test_production_engine_installer_and_updater_are_unchanged(self):
        for name in (
            "tachiyomi/data/engine/NimiEngine.kt",
            "tachiyomi/data/updater/NimivueBetaUpdateClient.kt",
            "tachiyomi/data/updater/NimivueBetaUpdateWork.kt",
            "tachiyomi/extension/ExtensionInstallSecurityPolicy.kt",
            "tachiyomi/extension/ExtensionSessionCopy.kt",
        ):
            path = JAVA / name
            self.assertEqual(subprocess.check_output(
                ["git", "show", "HEAD^:" + str(path.relative_to(ROOT))], cwd=ROOT,
            ), path.read_bytes(), name)


if __name__ == "__main__":
    unittest.main()
