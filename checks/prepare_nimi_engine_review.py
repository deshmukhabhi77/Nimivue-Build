#!/usr/bin/env python3
"""Apply Phase 2's exact passing CI formatter and the scoped Phase 3 engine overlay."""
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from prepare_source import apply_overlay

SOURCE = ROOT / "source"
format_patch = ROOT / "overlay/nimi-engine-base-format.patch"
assert hashlib.sha256(format_patch.read_bytes()).hexdigest() == "6ee2a28405817bee4dc56c3f6dfffe397161a66542d099b4ac1d477e389fd062"

def commit(message):
    subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
    subprocess.run(["git", "diff", "--cached", "--check"], cwd=SOURCE, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Nimivue Review", "-c", "user.email=review@localhost", "commit", "-qm", message],
        cwd=SOURCE,
        check=True,
    )

apply_overlay(SOURCE, "nimi-engine-base-format", 3, ("app/src/main/java/eu/kanade/tachiyomi/data/updater/",))
commit("Exact passing Phase 2 CI formatting")
apply_overlay(
    SOURCE,
    "nimi-engine-phase3",
    9,
    (
        "app/src/main/java/eu/kanade/tachiyomi/App.kt",
        "app/src/main/java/eu/kanade/tachiyomi/data/engine/",
        "app/src/main/java/eu/kanade/tachiyomi/ui/browse/anime/source/globalsearch/AnimeSearchScreenModel.kt",
        "app/src/main/java/eu/kanade/tachiyomi/ui/browse/manga/source/globalsearch/MangaSearchScreenModel.kt",
        "app/src/main/java/eu/kanade/presentation/more/settings/screen/NimiEngineCard.kt",
        "app/src/main/res/values/nimivue_engine.xml",
        "app/src/test/java/eu/kanade/tachiyomi/data/engine/",
    ),
)
commit("Reviewed cover cache and bounded source search changes")
print("PASS: Phase 2 CI formatting and Phase 3 engine changes applied exactly.")
