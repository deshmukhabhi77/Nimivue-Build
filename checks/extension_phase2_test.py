"""Static integration checks; actual Kotlin policy unit tests are run by CI."""
from pathlib import Path
import sys
import unittest

ROOT = Path(sys.argv.pop(1)).resolve()
APP = ROOT / "app/src/main/java/eu/kanade"
EXT = APP / "tachiyomi/extension"
DOMAIN = ROOT / "domain/src/main/java/mihon/domain/extensionrepo"

class ExtensionPhaseTwoTest(unittest.TestCase):
    def test_installed_artifact_must_be_reviewed_before_any_class_loader(self):
        for kind in ("anime", "manga"):
            loader = (EXT / kind / "util" / f"{kind.title()}ExtensionLoader.kt").read_text()
            self.assertLess(loader.index("pkgInfo.extensionArtifactIdentity("), loader.index("ChildFirstPathClassLoader(appInfo.sourceDir"))
            self.assertIn("artifact == null || !trustExtension.isTrusted", loader)
            self.assertIn("artifactSha256 = artifact?.digest", loader)
        identity = (EXT / "ExtensionArtifactIdentity.kt").read_text()
        self.assertIn("if (!shared", identity)
        self.assertIn("splitSourceDirs.isNullOrEmpty()", identity)
        self.assertIn("signing.current.singleOrNull()", identity)
        self.assertIn("file.extensionDigest()", identity)

    def test_approvals_are_device_local_and_exact(self):
        prefs = (APP / "domain/source/service/SourcePreferences.kt").read_text()
        self.assertIn('Preference.appStateKey("verified_extension_artifacts_v1")', prefs)
        for kind in ("anime", "manga"):
            trust = (APP / "domain/extension" / kind / "interactor" / f"Trust{kind.title()}Extension.kt").read_text()
            self.assertIn("ExtensionArtifactPolicy.approvalKey", trust)
            self.assertNotIn("getAll()", trust)
            self.assertIn("verifiedExtensionArtifacts", trust)

    def test_downloads_are_bounded_and_optional_catalog_digest_checked(self):
        for kind in ("anime", "manga"):
            installer = (EXT / kind / "util" / f"{kind.title()}ExtensionInstaller.kt").read_text()
            self.assertIn("ExtensionArtifactPolicy.validSize(total)", installer)
            self.assertIn("ExtensionArtifactPolicy.MAX_APK_BYTES", installer)
            self.assertLess(installer.index("matchesExpectedDigest"), installer.index("installApk(id, file.getUriCompat(context))"))
            self.assertIn("check(file.setReadOnly())", installer)

    def test_no_automatic_repository_enrollment(self):
        manga = (DOMAIN / "manga/interactor/CreateMangaExtensionRepo.kt").read_text()
        self.assertIn("RepositoryFingerprintPolicy.reviewed(reviewedFingerprint", manga)
        manga_update = (DOMAIN / "manga/interactor/UpdateMangaExtensionRepo.kt").read_text()
        self.assertIn("RepositoryFingerprintPolicy.unchanged", manga_update)
        anime = (ROOT / "data/src/main/java/mihon/data/extension/anime/repository/AnimeExtensionStoreRepositoryImpl.kt").read_text()
        self.assertIn("RepositoryFingerprintPolicy.reviewed(reviewedFingerprint", anime)
        self.assertIn("RepositoryFingerprintPolicy.unchanged", anime)

    def test_legacy_private_files_do_not_gain_execution_approval(self):
        for kind in ("anime", "manga"):
            manager = (EXT / kind / f"{kind.title()}ExtensionManager.kt").read_text()
            self.assertIn("!extension.isShared", manager)
            self.assertIn("canonicalAvailable(extension)", manager)
            self.assertIn("extension.artifactSha256", manager)
        dialog = (APP / "presentation/browse/manga/MangaExtensionsScreen.kt").read_text()
        self.assertIn('Text(text = "Not now")', dialog)

    def test_manga_publisher_snapshot_persists_from_catalog_to_install(self):
        model = (EXT / "manga/model/MangaExtension.kt").read_text()
        api = (EXT / "manga/api/MangaExtensionApi.kt").read_text()
        manager = (EXT / "manga/MangaExtensionManager.kt").read_text()
        installer = (EXT / "manga/util/MangaExtensionInstaller.kt").read_text()
        self.assertIn("val repositoryFingerprint: String", model)
        self.assertIn("repositoryFingerprint = repo.signingKeyFingerprint", api)
        self.assertIn("sameRepositoryFingerprint(", manager)
        self.assertIn("extension.repositoryFingerprint", manager)
        self.assertIn("current.repositoryFingerprint", manager)
        self.assertIn("sameRepositoryFingerprint(", installer)
        self.assertLess(installer.index("sameRepositoryFingerprint("), installer.index("matchesArchive("))
        self.assertIn("val repositoryFingerprint = extension.repositoryFingerprint", installer)

if __name__ == "__main__":
    unittest.main(verbosity=2)
