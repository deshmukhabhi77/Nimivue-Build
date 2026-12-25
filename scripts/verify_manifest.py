#!/usr/bin/env python3
"""Fail closed on unexpected APK manifest permissions or exposed installer components."""
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
PACKAGE = "com.dhiyugata.nimivue.beta"
ALLOWED = {
    "android.permission." + permission for permission in (
        "INTERNET", "ACCESS_NETWORK_STATE", "ACCESS_WIFI_STATE", "MANAGE_EXTERNAL_STORAGE",
        "FOREGROUND_SERVICE", "WAKE_LOCK", "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
        "REQUEST_INSTALL_PACKAGES", "REQUEST_DELETE_PACKAGES", "QUERY_ALL_PACKAGES",
        "POST_NOTIFICATIONS", "READ_APP_SPECIFIC_LOCALES", "FOREGROUND_SERVICE_DATA_SYNC",
        "RECEIVE_BOOT_COMPLETED", "USE_BIOMETRIC", "USE_FINGERPRINT", "WRITE_EXTERNAL_STORAGE",
        "READ_EXTERNAL_STORAGE", "READ_MEDIA_AUDIO", "READ_MEDIA_IMAGES", "READ_MEDIA_VIDEO",
    )
} | {PACKAGE + ".DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"}

REQUIRED = {"android.permission.INTERNET", "android.permission.REQUEST_INSTALL_PACKAGES"}
INSTALL_COMPONENTS = {
    "eu.kanade.tachiyomi.extension." + kind + ".util." + kind.title() + suffix
    for kind in ("anime", "manga") for suffix in ("ExtensionInstallActivity", "ExtensionInstallService")
}
INSTALL_COMPONENTS.add("eu.kanade.tachiyomi.data.updater.NimivueBetaUpdateReceiver")


def validate(root):
    assert root.tag == "manifest" and root.get("package") == PACKAGE
    assert root.get(ANDROID + "versionCode") == "2014"
    assert root.get(ANDROID + "versionName") == "1.0.13"
    permissions = {
        element.get(ANDROID + "name")
        for element in root if element.tag.startswith("uses-permission")
    }
    assert REQUIRED <= permissions <= ALLOWED, f"Missing/unexpected permissions: {REQUIRED - permissions}, {permissions - ALLOWED}"
    app = root.find("application")
    assert app is not None
    assert app.get(ANDROID + "debuggable", "false") == "false"
    assert app.get(ANDROID + "allowBackup") == "false"
    components = {c.get(ANDROID + "name"): c for c in app if c.tag in ("activity", "activity-alias", "service", "receiver", "provider")}
    assert INSTALL_COMPONENTS <= components.keys(), "Expected install component missing"
    for name, component in components.items():
        assert name is not None and "shizuku" not in name.lower()
        assert name != "androidx.compose.ui.tooling.PreviewActivity", "Exported development tooling still present"
        if name in INSTALL_COMPONENTS or component.tag == "provider":
            assert component.get(ANDROID + "exported") == "false", f"Externally accessible {name}"
    return permissions, {name for name, component in components.items() if component.get(ANDROID + "exported") == "true"}


def main():
    analyzer = Path(os.environ["ANDROID_HOME"]) / "cmdline-tools/latest/bin/apkanalyzer"
    baseline = None
    for arg in sys.argv[1:]:
        apk = Path(arg)
        xml = subprocess.check_output([str(analyzer), "manifest", "print", apk], text=True)
        manifest = ET.fromstring(xml)
        evidence = validate(manifest)
        assert baseline is None or evidence == baseline, "ABI manifest security mismatch"
        baseline = evidence
        print(f"PASS: {apk.name}: {len(evidence[0])} allowed permissions, {len(evidence[1])} exported components")
    assert baseline is not None and len(sys.argv) == 3


if __name__ == "__main__":
    main()
