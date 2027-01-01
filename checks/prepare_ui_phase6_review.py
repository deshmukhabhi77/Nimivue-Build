#!/usr/bin/env python3
"""Apply the UI-only review to the exact, verified Phase 5 source."""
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
# Phase 5's 117 JVM tests passed; its formatter produced no changes.
manifest = json.loads((ROOT / "overlay/extension-phase5-manifest.json").read_text())
for name, row in manifest.items():
    assert hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() == row["after"], name

apply_overlay(
    SOURCE, "ui-phase6", 16, (
        "app/src/main/java/eu/kanade/presentation/",
        "app/src/main/java/eu/kanade/tachiyomi/ui/home/HomeScreen.kt",
        "app/src/main/res/values/nimivue_20_design.xml",
        "app/src/test/java/eu/kanade/presentation/nimivue/NimivueUiGeometryTest.kt",
    ),
)
subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
subprocess.run(["git", "diff", "--cached", "--check"], cwd=SOURCE, check=True)
subprocess.run(
    ["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost",
     "commit", "-qm", "Reviewed Nimivue adaptive navigation and presentation improvements"],
    cwd=SOURCE, check=True,
)
print("PASS: Phase 5 hashes and sixteen exact UI-only source changes verified.")
