#!/usr/bin/env python3
"""Apply the startup-only review on the exact passing Phase 3 source."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare_source import apply_overlay

SOURCE = ROOT / "source"
# Phase 3 run 53121033399 succeeded with a zero-byte formatter patch. Its
# checked artifact therefore requires no further source changes.
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=SOURCE)
phase3_manifest = json.loads((ROOT / "overlay/nimi-engine-phase3-manifest.json").read_text())
for name, row in phase3_manifest.items():
    assert hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() == row["after"], name

apply_overlay(
    SOURCE, "startup-phase4", 6,
    (
        "app/src/main/java/eu/kanade/tachiyomi/ui/main/LaunchSplashPolicy.kt",
        "app/src/main/java/eu/kanade/tachiyomi/ui/main/MainActivity.kt",
        "app/src/main/java/eu/kanade/tachiyomi/ui/main/StartupExtensionCheckGate.kt",
        "app/src/main/java/eu/kanade/tachiyomi/ui/main/StartupExtensionUpdateMaintenance.kt",
        "app/src/test/java/eu/kanade/tachiyomi/ui/main/LaunchSplashPolicyTest.kt",
        "app/src/test/java/eu/kanade/tachiyomi/ui/main/StartupExtensionCheckGateTest.kt",
    ),
)
subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
subprocess.run(["git", "diff", "--cached", "--check"], cwd=SOURCE, check=True)
subprocess.run(
    ["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost",
     "commit", "-qm", "Reviewed startup and automatic extension check efficiency changes"],
    cwd=SOURCE, check=True,
)
print("PASS: exact passing Phase 3 source and six scoped Phase 4 changes verified.")
