#!/usr/bin/env python3
"""Static startup, lifecycle and security preservation checks; JVM tests exercise timing and cancellation."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(sys.argv.pop(1)).resolve()
MAIN = ROOT / "app/src/main/java/eu/kanade/tachiyomi/ui/main"
MANIFEST = Path(__file__).resolve().parents[1] / "overlay/startup-phase4-manifest.json"


class StartupReviewTest(unittest.TestCase):
    def test_only_startup_paths_changed(self):
        expected = set(json.loads(MANIFEST.read_text()))
        changed = set(subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD^", "HEAD"], cwd=ROOT, text=True,
        ).splitlines())
        self.assertEqual(expected, changed)
        self.assertEqual(len(expected), 6)
        # Critical earlier review code is byte-identical.
        for name in (
            "app/src/main/java/eu/kanade/tachiyomi/App.kt",
            "app/src/main/java/eu/kanade/tachiyomi/data/engine/NimiEngine.kt",
            "app/src/main/java/eu/kanade/tachiyomi/data/updater/NimivueBetaUpdateWork.kt",
            "app/src/main/java/eu/kanade/tachiyomi/data/updater/NimivueBetaUpdateClient.kt",
            "app/src/main/java/eu/kanade/tachiyomi/extension/anime/api/AnimeExtensionApi.kt",
            "app/src/main/java/eu/kanade/tachiyomi/extension/manga/api/MangaExtensionApi.kt",
        ):
            self.assertEqual((ROOT / name).read_bytes(), subprocess.check_output(
                ["git", "show", f"HEAD^:{name}"], cwd=ROOT,
            ))

    def test_splash_releases_on_readiness_and_preserves_timeout(self):
        policy = (MAIN / "LaunchSplashPolicy.kt").read_text()
        self.assertNotIn("SPLASH_MIN_DURATION", policy)
        self.assertIn("SPLASH_MAX_DURATION = 5_000L", policy)
        self.assertIn("return !ready && elapsedMillis <= SPLASH_MAX_DURATION", policy)
        self.assertLess(policy.index("handleIntent()"), policy.index("resetIncognito()"))
        activity = (MAIN / "MainActivity.kt").read_text()
        self.assertLess(activity.index("Migrator.awaitAndRelease()"), activity.index("setComposeContent {"))
        self.assertIn("ready = completeInitialLaunch(", activity)

    def test_ota_cleanup_and_schedule_are_off_main_in_original_order(self):
        code = (MAIN / "MainActivity.kt").read_text().split("private fun CheckForUpdates()", 1)[1]
        ota = code.split("// Avoid competing", 1)[0]
        self.assertIn("withIOContext {", ota)
        self.assertIn("otaStartupMutex.withLock {", ota)
        self.assertLess(ota.index("AppUpdateDownloadJob.stop"), ota.index("NimivueBetaUpdateWork.schedule"))
        self.assertIn("if (NimivueBetaUpdateClient.enabled)", ota)
        self.assertNotIn("delay(", ota)

    def test_automatic_checks_are_foreground_delayed_and_independent(self):
        main = (MAIN / "MainActivity.kt").read_text()
        body = main.split("private fun CheckForUpdates()", 1)[1].split("private fun ShowOnboarding()", 1)[0]
        self.assertIn("lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED)", body)
        self.assertLess(body.index("delay(StartupExtensionCheckGate.FOREGROUND_DELAY_MILLIS)"),
                        body.index("StartupExtensionUpdateMaintenance.check(context.applicationContext)"))
        self.assertNotIn("AnimeExtensionApi().checkForUpdates", body)
        maintenance = (MAIN / "StartupExtensionUpdateMaintenance.kt").read_text()
        self.assertIn("= withIOContext {", maintenance)
        self.assertIn('ANIME("anime")', maintenance)
        self.assertIn('MANGA("manga")', maintenance)
        self.assertIn('"${family.key}_attempt"', maintenance)
        self.assertIn('"${family.key}_completed"', maintenance)
        self.assertIn("appContext.activeNetworkState().isOnline", maintenance)
        self.assertIn("AnimeExtensionApi().checkForUpdates(appContext)", maintenance)
        self.assertIn("MangaExtensionApi().checkForUpdates(appContext)", maintenance)
        self.assertIn("currentCoroutineContext().ensureActive()", maintenance)

    def test_attempt_and_completion_order_and_cancellation_guard(self):
        gate = (MAIN / "StartupExtensionCheckGate.kt").read_text()
        self.assertIn("mutex.withLock", gate)
        self.assertIn("FOREGROUND_DELAY_MILLIS = 2_000L", gate)
        self.assertIn("COMPLETED_INTERVAL_MILLIS = 12L * 60 * 60 * 1_000", gate)
        self.assertIn("RETRY_INTERVAL_MILLIS = 30L * 60 * 1_000", gate)
        self.assertLess(gate.index("recordAttempt(now)"), gate.index("check()"))
        self.assertLess(gate.index("check()"), gate.index("recordCompletion(nowMillis())"))
        self.assertIn("currentCoroutineContext().ensureActive()", gate.split("check()", 1)[1])
        self.assertIn("!isDue(now, history) || !eligible()", gate)


if __name__ == "__main__":
    unittest.main()
