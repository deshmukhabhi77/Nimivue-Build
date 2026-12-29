#!/usr/bin/env python3
"""Read-only, conservative reference inventory. Findings are leads, not removal approval."""
from pathlib import Path
import re, json, collections
ROOT = Path("source")
assert ROOT.is_dir()
suffixes = {".kt", ".kts", ".java", ".xml", ".toml", ".properties", ".pro", ".lua", ".sql", ".sq", ".sqm"}
files = sorted(p for p in ROOT.rglob("*") if p.is_file() and p.suffix in suffixes and ".git" not in p.parts and "build" not in p.parts)
contents = [(str(p.relative_to(ROOT)), p.read_text(errors="replace").splitlines()) for p in files]
targets = [
    "AppUpdateChecker", "AppUpdateNotifier", "AppUpdateDownloadJob",
    "onDownloadStarted", "onProgressChange", "onDownloadError", "promptUpdate",
    "downloadAppUpdatePendingBroadcast", "cancelDownloadAppUpdatePendingBroadcast",
    "UPDATER_ENABLED", "RELEASE_TAG", "RELEASE_URL", "GITHUB_REPO",
    "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS", "ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
    "ACCESS_WIFI_STATE", "WifiManager", "READ_APP_SPECIFIC_LOCALES",
    "QUERY_ALL_PACKAGES", "REQUEST_INSTALL_PACKAGES", "REQUEST_DELETE_PACKAGES",
    "MANAGE_EXTERNAL_STORAGE", "aniyomi.lua", "SHIZUKU", "PRIVATE",
    "eu.kanade.tachiyomi.ANIMESEARCH", "eu.kanade.tachiyomi.SEARCH",
]
print(f"Scanned {len(files)} source/config files. Includes tests and compatibility declarations.")
for symbol in targets:
    pat = re.compile(r"(?<![\w.])" + re.escape(symbol) + r"(?!\w)")
    # Qualified names and permissions can be preceded by a dot.
    pat = re.compile(r"(?<!\w)" + re.escape(symbol) + r"(?!\w)")
    hits = [(p, n, line.strip()[:200]) for p, lines in contents for n, line in enumerate(lines, 1) if pat.search(line)]
    print(f"\n=== {symbol}: {len(hits)} matching lines ===")
    for p, n, line in hits[:65]:
        print(f"{p}:{n}: {line}")
    if len(hits)>65:
        print(f"... {len(hits)-65} more")
print("\nNo resources, installed user data, API classes, code, or permissions were changed.")
print("Reflection, native and external extension references require further review; absence of text references is not proof of safe removal.")
