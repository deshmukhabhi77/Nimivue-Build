#!/usr/bin/env python3
"""Static integration/scope checks; JVM tests exercise queue, copy and UI state behavior."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(sys.argv.pop(1)).resolve()
JAVA = ROOT / "app/src/main/java/eu/kanade/tachiyomi"
EXT = JAVA / "extension"
MANIFEST = Path(__file__).resolve().parents[1] / "overlay/extension-phase5-manifest.json"


class ExtensionPhase5ReviewTest(unittest.TestCase):
    def test_exact_scope_and_trust_policy_unchanged(self):
        expected = set(json.loads(MANIFEST.read_text()))
        changed = set(subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD^", "HEAD"], cwd=ROOT, text=True,
        ).splitlines())
        self.assertEqual(expected, changed)
        self.assertEqual(len(expected), 16)
        for name in (
            "extension/ExtensionInstallSecurityPolicy.kt", "extension/ExtensionArtifactPolicy.kt",
            "extension/ExtensionArchiveSigners.kt", "extension/ExtensionArtifactIdentity.kt",
            "extension/anime/util/AnimeExtensionLoader.kt", "extension/manga/util/MangaExtensionLoader.kt",
            "extension/anime/util/AnimeExtensionInstallActivity.kt", "extension/manga/util/MangaExtensionInstallActivity.kt",
            "data/engine/NimiEngine.kt", "data/updater/NimivueBetaUpdateWork.kt", "ui/main/MainActivity.kt",
        ):
            target = JAVA / name
            before = subprocess.check_output(["git", "show", "HEAD^:" + str(target.relative_to(ROOT))], cwd=ROOT)
            self.assertEqual(before, target.read_bytes(), name)

    def test_download_ownership_and_cleanup_are_guarded(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            code = (EXT / kind / "util" / f"{cap}ExtensionInstaller.kt").read_text()
            self.assertIn("withUIContext {", code)
            self.assertIn("if (pkgName in activeDownloads) return@withUIContext null", code)
            self.assertIn("ownedId = id", code)
            self.assertIn("if (ownedId != null && activeDownloads[pkgName] == ownedId) cancelInstall(pkgName)", code)
            self.assertIn("val downloadStatus = withIOContext {", code)
            self.assertIn("activeDownloads[expectedPackage] != id", code)
            self.assertIn("downloadsStateFlows.remove(downloadId)?.value = InstallStep.Idle", code)
            self.assertIn(f"Installer{cap}.cancelInstallQueue(context, downloadId)", code)
            self.assertIn("matchesArchive(", code)
            self.assertIn("file.setReadOnly()", code)

    def test_both_queues_track_active_and_teardown_pending(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            base = (EXT / kind / "installer" / f"Installer{cap}.kt").read_text()
            self.assertIn("ExtensionInstallQueue<Entry>", base)
            self.assertIn("if (!ready || queue.active != null) return", base)
            self.assertIn("if (queue.isIdle) service.stopSelf()", base)
            self.assertIn("queue.drain().forEach", base)
            self.assertIn("if (isActiveDownload(entry))", base)

    def test_copy_off_main_and_commit_only_current_request(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            code = (EXT / kind / "installer" / f"PackageInstallerInstaller{cap}.kt").read_text()
            self.assertIn("Dispatchers.Main.immediate", code)
            self.assertIn("withContext(Dispatchers.IO)", code)
            self.assertLess(code.index("ExtensionSessionCopy.copy("), code.index("session.fsync(output)"))
            self.assertLess(code.index("session.fsync(output)"), code.index("session.commit(intentSender)"))
            self.assertIn("if (activeSession != (entry to sessionId)) return@launch", code)
            before_commit = code.split("// Commit only", 1)[1].split("session.commit", 1)[0]
            self.assertIn("ensureActive()", before_commit)
            self.assertIn("if (!isActiveDownload(entry))", before_commit)
            self.assertIn("prepareJob?.cancel()", code)
            self.assertIn("installScope.cancel()", code)
            self.assertIn("PackageInstaller.SessionParams.USER_ACTION_REQUIRED", code)
            self.assertIn("matchesCallback", code)
        copier = (EXT / "ExtensionSessionCopy.kt").read_text()
        self.assertIn("check(copied == expectedBytes)", copier)
        self.assertIn("copied + count <= expectedBytes", copier)

    def test_retry_and_package_alias_state_are_used_by_both_screens(self):
        for kind in ("anime", "manga"):
            cap = kind.title()
            code = (JAVA / "ui/browse" / kind / "extension" / f"{cap}ExtensionsScreenModel.kt").read_text()
            self.assertIn("ExtensionInstallUiState()", code)
            self.assertIn("map[installKey(it)]", code)
            self.assertIn("currentDownloads.begin(key, currentCoroutineContext().job)", code)
            self.assertIn("currentDownloads.cancel(installKey(extension))", code)
            self.assertIn("currentDownloads.finish(key)", code)
            self.assertIn("currentDownloads.update(key, InstallStep.Error)", code)
            self.assertIn("ExtensionInstallUiState.rowKey(extension.pkgName, sourceId)", code)


if __name__ == "__main__":
    unittest.main()
