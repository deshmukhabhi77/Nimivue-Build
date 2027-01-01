#!/usr/bin/env python3
"""Verify scope and integration of the seven reviewed UI areas."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(sys.argv.pop(1)).resolve()
MAIN = ROOT / "app/src/main"
JAVA = MAIN / "java/eu/kanade"
UI = JAVA / "presentation"
MANIFEST = Path(__file__).resolve().parents[1] / "overlay/ui-phase6-manifest.json"


class UiPhase6ReviewTest(unittest.TestCase):
    def test_scope_excludes_engine_player_installer_updater_and_brand_assets(self):
        paths = set(json.loads(MANIFEST.read_text()))
        changed = set(subprocess.check_output(
            ["git", "diff", "--name-only", "HEAD^", "HEAD"], cwd=ROOT, text=True,
        ).splitlines())
        self.assertEqual(paths, changed)
        self.assertEqual(16, len(paths))
        self.assertTrue(all(p.startswith("app/src/main/java/eu/kanade/presentation/") or p in {
            "app/src/main/java/eu/kanade/tachiyomi/ui/home/HomeScreen.kt",
            "app/src/main/res/values/nimivue_20_design.xml",
            "app/src/test/java/eu/kanade/presentation/nimivue/NimivueUiGeometryTest.kt",
        } for p in paths))
        for name in (
            "tachiyomi/data/engine/NimiEngine.kt",
            "tachiyomi/data/updater/NimivueBetaUpdateWork.kt",
            "tachiyomi/extension/ExtensionInstallSecurityPolicy.kt",
            "tachiyomi/extension/ExtensionSessionCopy.kt",
            "presentation/nimivue/NimivueDesign.kt",
        ):
            path = JAVA / name
            before = subprocess.check_output(["git", "show", "HEAD^:" + str(path.relative_to(ROOT))], cwd=ROOT)
            self.assertEqual(before, path.read_bytes(), name)

    def test_navigation_adaptation_and_reselection(self):
        source = (JAVA / "tachiyomi/ui/home/HomeScreen.kt").read_text()
        self.assertIn("NimivueUiGeometry.navigation(", source)
        self.assertIn("metrics.minHeight.dp", source)
        self.assertIn("metrics.labelLines", source)
        self.assertEqual(2, source.count("NimivueUiGeometry.badgeLabel(count)"))
        self.assertEqual(2, source.count("contentDescription = desc"))
        self.assertIn("tab.onReselect(navigator)", source)
        self.assertIn("role = Role.Tab", source)

    def test_library_selection_and_empty_tab_guard(self):
        entry = (UI / "library/components/CommonEntryItem.kt").read_text()
        self.assertIn("MaterialTheme.colorScheme.secondaryContainer", entry)
        self.assertIn("MaterialTheme.colorScheme.onSecondaryContainer", entry)
        self.assertIn("selected = true", entry)
        self.assertIn("onLongClick = onLongClick", entry)
        tabs = (UI / "library/components/LibraryTabs.kt").read_text()
        self.assertLess(tabs.index("if (categories.isEmpty()) return"), tabs.index("selectedTabIndex ="))
        self.assertIn("onTabItemClick(index)", tabs)

    def test_browse_rows_preserve_actions_and_touch_targets(self):
        source = (UI / "browse/BaseBrowseItem.kt").read_text()
        self.assertIn(".heightIn(min = 64.dp)", source)
        self.assertIn("onClick = onClickItem", source)
        self.assertIn("onLongClick = onLongClickItem", source)
        self.assertIn("action()", source)

    def test_search_header_action_and_adaptive_results(self):
        source = (UI / "browse/GlobalSearchResultItems.kt").read_text()
        self.assertIn("clickable(role = Role.Button, onClick = onClick)", source)
        self.assertIn("Modifier.weight(1f)", source)
        self.assertIn(".heightIn(min = 56.dp)", source)
        self.assertNotIn("IconButton(", source)
        self.assertIn("MR.strings.unknown_error", source)
        for name in ("anime/components/GlobalAnimeSearchCardRow.kt", "manga/components/GlobalMangaSearchCardRow.kt",
                     "GlobalSerachCard.kt"):
            card = (UI / "browse" / name).read_text()
            self.assertIn("NimivueUiGeometry.searchCardWidth(", card)
            self.assertIn("InLibraryBadge", card)
            self.assertIn("onLongClick = onLongClick", card)

    def test_extension_failure_visibility_with_retry_and_trust_actions(self):
        status = (UI / "browse/ExtensionInstallStatus.kt").read_text()
        for step in ("Pending", "Downloading", "Installing", "Error", "Idle", "Installed"):
            self.assertIn("InstallStep." + step, status)
        self.assertIn("LiveRegionMode.Polite", status)
        self.assertIn("nimivue_extension_install_failed", status)
        self.assertIn("MaterialTheme.colorScheme.error", status)
        for kind in ("anime", "manga"):
            source = (UI / "browse" / kind / f"{kind.title()}ExtensionsScreen.kt").read_text()
            self.assertIn("ExtensionInstallStatus(installStep)", source)
            self.assertIn("MR.strings.action_retry", source)
            self.assertIn("MR.strings.action_cancel", source)
            self.assertIn("MR.strings.ext_untrusted", source)
        xml = ET.parse(MAIN / "res/values/nimivue_20_design.xml").getroot()
        self.assertEqual(xml.find("string[@name='nimivue_extension_install_failed']").text, "Installation failed")

    def test_control_center_preserves_settings_and_mode_callbacks(self):
        settings = (UI / "more/settings/screen/SettingsMainScreen.kt").read_text()
        self.assertIn("ControlCenterGeometry.columns(", settings)
        self.assertIn("if (it >= 0) state.animateScrollToItem(it)", settings)
        self.assertIn("navigator.navigate(NimivueUpdatesScreen(), false)", settings)
        more = (UI / "more/MoreScreen.kt").read_text()
        self.assertIn("ControlCenterGeometry.columns(maxWidth.value", more)
        self.assertIn("onCheckedChanged = onDownloadedOnlyChange", more)
        self.assertIn("onCheckedChanged = onIncognitoModeChange", more)
        self.assertIn("contentColor = palette.activeLabel", more)
        self.assertIn("color = palette.inactive", more)


if __name__ == "__main__":
    unittest.main()
