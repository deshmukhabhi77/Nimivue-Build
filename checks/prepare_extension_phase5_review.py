#!/usr/bin/env python3
"""Apply the installer reliability review on the exact passing Phase 4 source."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare_source import apply_overlay

SOURCE = ROOT / "source"
# Phase 4 passed 105 JVM tests and its CI formatting patch was zero bytes.
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=SOURCE)
phase4_manifest = json.loads((ROOT / "overlay/startup-phase4-manifest.json").read_text())
for name, row in phase4_manifest.items():
    assert hashlib.sha256((SOURCE / name).read_bytes()).hexdigest() == row["after"], name

apply_overlay(
    SOURCE, "extension-phase5", 16,
    (
        "app/src/main/java/eu/kanade/tachiyomi/extension/",
        "app/src/main/java/eu/kanade/tachiyomi/ui/browse/anime/extension/AnimeExtensionsScreenModel.kt",
        "app/src/main/java/eu/kanade/tachiyomi/ui/browse/manga/extension/MangaExtensionsScreenModel.kt",
        "app/src/test/java/eu/kanade/tachiyomi/extension/",
    ),
)
subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
subprocess.run(["git", "diff", "--cached", "--check"], cwd=SOURCE, check=True)
subprocess.run(
    ["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost",
     "commit", "-qm", "Reviewed extension installation lifecycle and retry improvements"],
    cwd=SOURCE, check=True,
)
print("PASS: exact Phase 4 source and sixteen scoped Phase 5 changes verified.")
