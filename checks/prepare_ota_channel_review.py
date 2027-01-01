#!/usr/bin/env python3
"""Replay the exact 2021 formatter and updater-only review overlay after baseline reconstruction."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare_source import apply_overlay

SOURCE = ROOT / "source"
format_patch = ROOT / "overlay/ota-channel-base-format.patch"
assert hashlib.sha256(format_patch.read_bytes()).hexdigest() == "b804bc8f7d294a81ac23d46b22a6bc3f0f1c2d4bb11c00e7c916db7192a9b4d3"
apply_overlay(SOURCE, "ota-channel-base-format", 2, ("app/src/main/java/eu/kanade/tachiyomi/ui/player/",))
subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
subprocess.run(["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost", "commit", "-qm", "Exact build 2021 CI formatter"], cwd=SOURCE, check=True)
apply_overlay(
    SOURCE, "ota-channel-phase2", 10,
    ("app/build.gradle.kts", "app/src/main/java/eu/kanade/tachiyomi/data/updater/", "app/src/main/java/eu/kanade/presentation/more/settings/screen/about/", "app/src/test/java/eu/kanade/tachiyomi/data/updater/", "app/src/main/res/values/nimivue_brand.xml", "scripts/installer_security_test.py"),
)
subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
subprocess.run(["git", "diff", "--cached", "--check"], cwd=SOURCE, check=True)
subprocess.run(["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost", "commit", "-qm", "Reviewed OTA channel changes only"], cwd=SOURCE, check=True)
print("PASS: pinned 2021 formatter and exact updater-only overlay replayed.")
