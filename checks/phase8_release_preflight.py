#!/usr/bin/env python3
"""Production candidate must use exactly the passed Phase 6 source, not test-only Phase 7."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SRC = Path(sys.argv[1]).resolve()
ROOT = Path(__file__).resolve().parents[1]
manifest = json.loads((ROOT / "overlay/ui-phase6-manifest.json").read_text())
for path, row in manifest.items():
    assert hashlib.sha256((SRC / path).read_bytes()).hexdigest() == row["after"], path
assert not subprocess.check_output(["git", "status", "--porcelain"], cwd=SRC)
gradle = (SRC / "app/build.gradle.kts").read_text()
assert 'applicationId = "com.dhiyugata.nimivue"' in gradle
assert 'applicationIdSuffix = if (labOptimized) ".beta" else ".debug"' in gradle
assert 'isDebuggable = false' in gradle
assert 'NIMIVUE_DEVICE_TEST' not in gradle and 'nimivue-device-test' not in gradle
client = (SRC / "app/src/main/java/eu/kanade/tachiyomi/data/updater/NimivueBetaUpdateClient.kt").read_text()
assert 'BuildConfig.APPLICATION_ID == NimivueBetaUpdatePolicy.PACKAGE_NAME && !BuildConfig.DEBUG' in client
policy = (SRC / "app/src/main/java/eu/kanade/tachiyomi/data/updater/NimivueBetaUpdatePolicy.kt").read_text()
assert 'PACKAGE_NAME = "com.dhiyugata.nimivue.beta"' in policy
storage = (SRC / "core/common/src/main/java/tachiyomi/core/common/storage/AndroidStorageFolderProvider.kt").read_text()
assert 'private val isolated' not in storage
assert 'Environment.getExternalStorageDirectory()' in storage
print("PASS: exact verified Phase 6 source, unchanged public beta identity and standard storage; test-only isolation excluded.")
