#!/usr/bin/env python3
"""Apply test-only packaging isolation to the exact passing Phase 6 source."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare_source import apply_overlay

SOURCE = ROOT / "source"
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=SOURCE)
phase6 = json.loads((ROOT / "overlay/ui-phase6-manifest.json").read_text())
for name, row in phase6.items():
    assert hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() == row["after"], name
apply_overlay(
    SOURCE, "device-phase7", 6, (
        "app/build.gradle.kts",
        "app/src/debug/res/values/lab_brand.xml",
        "app/src/main/res/values/nimivue_20_design.xml",
        "app/src/main/java/eu/kanade/tachiyomi/di/AppModule.kt",
        "app/src/main/java/eu/kanade/presentation/more/settings/screen/about/NimivueUpdatesScreen.kt",
        "core/common/src/main/java/tachiyomi/core/common/storage/AndroidStorageFolderProvider.kt",
    ),
)
subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
subprocess.run(["git", "diff", "--cached", "--check"], cwd=SOURCE, check=True)
subprocess.run(
    ["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost",
     "commit", "-qm", "Isolated physical-device test configuration"],
    cwd=SOURCE, check=True,
)
print("PASS: exact Phase 6 and six test-only isolation changes verified.")
