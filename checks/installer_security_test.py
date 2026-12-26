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
        self.assertIn("ExtensionInstaller.PRIVATE", pref)
        self.assertIn("ExtensionInstaller.SHIZUKU, ExtensionInstaller.PRIVATE -> return defaultValue()", pref)

    def test_callbacks_are_private_and_session_bound(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            base = JAVA / "tachiyomi/extension" / kind
            system = (base / "installer" / f"PackageInstallerInstaller{cap}.kt").read_text()
            self.assertIn("RECEIVER_NOT_EXPORTED", system)
            self.assertNotIn("RECEIVER_EXPORTED", system)
            self.assertIn("matchesCallback", system)
            self.assertIn("PackageInstaller.EXTRA_SESSION_ID", system)
            self.assertIn("MATCH_SYSTEM_ONLY", system)
            self.assertIn("FLAG_GRANT_PREFIX_URI_PERMISSION", system)

    def test_downloads_are_verified_and_private_install_is_removed(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            base = JAVA / "tachiyomi/extension" / kind / "util"
            installer = (base / f"{cap}ExtensionInstaller.kt").read_text()
            self.assertNotIn("DownloadCompletionReceiver", installer)
            self.assertIn("STATUS_SUCCESSFUL", installer)
            self.assertIn("matchesArchive", installer)
            self.assertIn("File.createTempFile", installer)
            self.assertNotIn("installPrivateExtensionFile", (base / f"{cap}ExtensionLoader.kt").read_text())
            self.assertIn("MATCH_SYSTEM_ONLY", (base / f"{cap}ExtensionInstallActivity.kt").read_text())

    def test_extension_downloads_match_version_and_repository_signer(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            installer = (JAVA / "tachiyomi/extension" / kind / "util" / f"{cap}ExtensionInstaller.kt").read_text()
            self.assertIn(f"extension: {cap}Extension.Available", installer)
            self.assertIn("expectedVersion = extension.versionCode", installer)
            self.assertIn("actualVersion = PackageInfoCompat.getLongVersionCode(archive)", installer)
            self.assertIn("expectedSigner = trustedFingerprint", installer)
            self.assertIn("currentSigners = signers.current", installer)
            self.assertIn("signingHistory = signers.history", installer)
            self.assertIn("installedExtensionSigner(expectedPackage, flags)", installer)
            self.assertLess(installer.index("ExtensionInstallSecurityPolicy.matchesArchive("), installer.index("installApk(id, file.getUriCompat(context))"))
        signer = (JAVA / "tachiyomi/extension/ExtensionArchiveSigners.kt").read_text()
        self.assertIn("apkContentsSigners", signer)
        self.assertIn("signingCertificateHistory", signer)
        policy = (JAVA / "tachiyomi/extension/ExtensionInstallSecurityPolicy.kt").read_text()
        self.assertIn("actualVersion == expectedVersion", policy)
        self.assertIn("currentSigners.singleOrNull()", policy)
        self.assertIn("trustedFingerprint in history", policy)

    def test_anime_store_refresh_does_not_silently_replace_the_signer(self):
        repo = (ROOT / "data/src/main/java/mihon/data/extension/anime/repository/AnimeExtensionStoreRepositoryImpl.kt").read_text()
        self.assertIn("RepositoryFingerprintPolicy.unchanged(store.signing_key, updated.signingKey)", repo)
        self.assertIn("Repository publisher is unverified or changed", repo)

    def test_backups_never_install_apks_or_grant_new_repo_trust(self):
        base = JAVA / "tachiyomi/data/backup/restore/restorers"
        restore = (base / "ExtensionsRestorer.kt").read_text()
        self.assertNotIn("writeBytes", restore)
        self.assertNotIn("startActivity", restore)
        for name in ("AnimeExtensionStoreRestorer", "MangaExtensionRepoRestorer"):
            repo = (base / f"{name}.kt").read_text()
            self.assertIn("manual review", repo)
            self.assertNotIn("upsert(", repo)
            self.assertNotIn("insert(", repo)

    def test_unverified_legacy_updater_is_retired(self):
        updater = (JAVA / "tachiyomi/data/updater/AppUpdateDownloadJob.kt").read_text()
        self.assertIn("Result.failure()", updater)
        self.assertNotIn("downloadApk(", updater)
        self.assertNotIn("promptInstall(", (JAVA / "tachiyomi/data/updater/AppUpdateNotifier.kt").read_text())

    def test_withdrawn_or_changed_ota_is_rejected_at_install(self):
        client = (JAVA / "tachiyomi/data/updater/NimivueBetaUpdateClient.kt").read_text()
        install = client.split("suspend fun install(context: Context, update: NimivueBetaUpdate) {", 1)[1].split("fun installIntent", 1)[0]
        self.assertLess(install.index("check(findVersion(context, update.versionCode) == update)"), install.index("context.startActivity(installIntent(context, file))"))
        self.assertIn("check(verified(context, update, it))", install)

if __name__ == "__main__":
    unittest.main()
