#!/usr/bin/env python3
"""Static integration checks; runtime policy behavior is exercised by Kotlin/JUnit tests."""
import unittest
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv.pop(1)).resolve()
JAVA = ROOT / "app/src/main/java/eu/kanade"
UPDATER = JAVA / "tachiyomi/data/updater"

class OtaChannelReviewTest(unittest.TestCase):
    def test_release_flags_and_channel_routing(self):
        policy = (UPDATER / "NimivueBetaUpdatePolicy.kt").read_text()
        client = (UPDATER / "NimivueBetaUpdateClient.kt").read_text()
        self.assertIn("draft != false || prerelease != channel.prerelease", policy)
        self.assertIn('release.opt("draft") as? Boolean', client)
        self.assertIn('release.opt("prerelease") as? Boolean', client)
        self.assertIn("tag(versionCode, selection.channel)", client)
        self.assertIn("update.channel == selection.channel", client)
        self.assertIn('NimivueBetaUpdatePolicy.RELEASES_API}/latest', client)
        store = (UPDATER / "NimivueOtaSelectionStore.kt").read_text()
        self.assertIn("BuildConfig.NIMIVUE_OTA_DEFAULT_CHANNEL", store)
        self.assertIn("putString(KEY_SELECTION, selection.key)", store)
        self.assertIn("nimivue-ota-default-channel", (ROOT / "app/build.gradle.kts").read_text())
        self.assertIn("archiveVersion == expectedVersion.toLong()", policy)
        self.assertIn('9920ebb17fcad8b086b7f1d482c67d8878de7db69aacc4adfa37f2b76b45b33c', policy)
        self.assertIn('com.dhiyugata.nimivue.beta', policy)

    def test_queued_and_notification_work_is_bound_to_selection_and_metadata(self):
        work = (UPDATER / "NimivueBetaUpdateWork.kt").read_text()
        self.assertIn("KEY_SELECTION to selection.key", work)
        self.assertIn("KEY_ASSET to update.assetName", work)
        self.assertIn("KEY_DIGEST to update.sha256", work)
        self.assertIn("KEY_SIZE to update.size", work)
        self.assertIn("check(update == expected)", work)
        self.assertIn("NimivueOtaSelection.parse(intent.getStringExtra", work)
        self.assertIn("cancelUniqueWork(downloadWork(old))", work)
        self.assertIn("appendPath(selection.key)", work)
        self.assertIn("NimivueOtaSelectionStore.runIfCurrent(context, selection)", work)

    def test_install_requires_fresh_release_and_active_selection(self):
        client = (UPDATER / "NimivueBetaUpdateClient.kt").read_text()
        install = client.split("suspend fun install(", 1)[1].split("private fun installIntent", 1)[0]
        self.assertLess(install.index("check(findVersion(context, update.versionCode, selection) == update)"), install.index("context.startActivity(installIntent(context, file))"))
        self.assertLess(install.index("check(verified(context, update, it))"), install.index("context.startActivity(installIntent(context, file))"))
        self.assertLess(install.index("NimivueOtaSelectionStore.runIfCurrent(context, selection)"), install.index("context.startActivity(installIntent(context, file))"))
        self.assertIn("PackageManager.MATCH_SYSTEM_ONLY", client)
        self.assertIn("Intent.ACTION_INSTALL_PACKAGE", client)

    def test_screen_has_selected_channel_and_scope_bound_actions(self):
        ui = (JAVA / "presentation/more/settings/screen/about/NimivueBetaUpdatesContent.kt").read_text()
        for key in ["nimivue_ota_channel_title", "nimivue_ota_channel_stable", "nimivue_ota_channel_beta", "nimivue_ota_channel_note"]:
            self.assertIn("R.string." + key, ui)
        self.assertIn("LaunchedEffect(selected, refresh)", ui)
        self.assertIn("downloadWork(selected)", ui)
        self.assertIn("NimivueBetaUpdateClient.install(context, it, selected)", ui)
        self.assertIn("NimivueBetaUpdatePolicy.tag(candidate.versionCode, selected.channel)", ui)
        resources = ET.parse(ROOT / "app/src/main/res/values/nimivue_brand.xml").getroot()
        names = [node.get("name") for node in resources.findall("string")]
        self.assertEqual(len(names), len(set(names)))

    def test_receiver_remains_private_and_provider_path_is_unchanged(self):
        manifest = ET.parse(ROOT / "app/src/main/AndroidManifest.xml").getroot()
        ns = "{http://schemas.android.com/apk/res/android}"
        receiver = next(r for r in manifest.iter("receiver") if r.get(ns+"name") == ".data.updater.NimivueBetaUpdateReceiver")
        self.assertEqual("false", receiver.get(ns+"exported"))
        client = (UPDATER / "NimivueBetaUpdateClient.kt").read_text()
        self.assertIn('"nimivue-beta-updates"', client)
        self.assertIn('"${update.channel.id}-${update.versionCode}-${update.sha256}.apk"', client)

if __name__ == "__main__":
    unittest.main()
