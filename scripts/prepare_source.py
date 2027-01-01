#!/usr/bin/env python3
"""Reconstruct 2019 application from pinned 2012 source, installer security overlays, and player stability overlay."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "source"
URL = "https://github.com/deshmukhabhi77/Nimivue/releases/download/nimivue-beta-2012/Nimivue-1.0.11-2012-Corresponding-Source.zip"
SHA = "b8854f26556a5a3ca3292a0db346ebdeeaf896a1c9803d9e78e5deeaf87cf30d"
APP_SHA = "25f8cdfe82ea33481be66024cde7f43812126babb6f67809f5491cb0d8a4960c"
SENSITIVE = re.compile(r"(^|/)(\.git($|/)|\.env($|\.)|local\.properties$|google-services\.json$|acra\.properties$)|\.(jks|keystore|p12|pem|key)$", re.I)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def apply_overlay(source, stem, expected_paths, allowed_prefixes):
    manifest = json.loads((ROOT / f"overlay/{stem}-manifest.json").read_text())
    patch = ROOT / f"overlay/{stem}.patch"
    assert len(manifest) == expected_paths
    for filename, row in manifest.items():
        rel = PurePosixPath(filename)
        assert not rel.is_absolute() and ".." not in rel.parts
        assert filename.startswith(allowed_prefixes) and not SENSITIVE.search(filename), filename
        target = source / filename
        assert target.resolve().is_relative_to(source.resolve()) and not target.is_symlink()
        if row["before"] is None:
            assert not target.exists() and row["after"], filename
        else:
            assert target.is_file() and digest(target) == row["before"], filename
    stats = subprocess.check_output(["git", "apply", "--numstat", "-z", str(patch)], cwd=source)
    paths = {line.split(b"\t", 2)[2].decode() for line in stats.split(b"\0") if line}
    assert paths == set(manifest), "Patch paths differ from reviewed manifest"
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=source, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=source, check=True)
    for filename, row in manifest.items():
        target = source / filename
        assert row["after"] is not None and target.is_file() and not target.is_symlink()
        assert digest(target) == row["after"], filename
    print(f"PASS: {expected_paths} exact {stem} source changes verified before and after")


def prepare():
    assert not SOURCE.exists(), "Use a fresh workspace"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        archive = tmp / "base.zip"
        subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error", "-o", str(archive), URL], check=True)
        assert archive.stat().st_size == 312912963 and digest(archive) == SHA, "Invalid public source archive"
        with zipfile.ZipFile(archive) as z:
            with z.open("application/application-source-2012.tar.gz") as inp, (tmp / "app.tar.gz").open("wb") as out:
                shutil.copyfileobj(inp, out)
        assert digest(tmp / "app.tar.gz") == APP_SHA
        with tarfile.open(tmp / "app.tar.gz", "r:gz") as t:
            for m in t.getmembers():
                p = PurePosixPath(m.name)
                assert not p.is_absolute() and ".." not in p.parts and p.parts[0] == "nimivue-1.0.11", m.name
                assert m.isfile() or m.isdir(), "Unexpected archive entry: " + m.name
                assert not SENSITIVE.search(m.name), "Sensitive filename in source archive"
            t.extractall(tmp, filter="data")
        shutil.move(str(tmp / "nimivue-1.0.11"), SOURCE)
    subprocess.run(["git", "init", "-q"], cwd=SOURCE, check=True)
    apply_overlay(SOURCE, "installer-security-2013", 24, ("app/src/",))
    apply_overlay(
        SOURCE, "installer-integrity-2014", 6, (
            "app/src/main/java/eu/kanade/tachiyomi/extension/",
            "app/src/test/java/eu/kanade/tachiyomi/extension/",
            "data/src/main/java/mihon/data/extension/anime/repository/",
        ),
    )
    apply_overlay(SOURCE, "nimi-engine-stability-2015", 12, ("app/src/",))
    apply_overlay(SOURCE, "extension-trust-2016", 35, ("app/src/", "data/src/", "domain/src/"))
    apply_overlay(SOURCE, "format-reviewed-2016", 10, ("app/src/",))
    apply_overlay(SOURCE, "publisher-snapshot-2017", 6, ("app/src/",))
    apply_overlay(SOURCE, "player-lifecycle-2018", 4, ("app/src/",))
    apply_overlay(SOURCE, "player-lifecycle-2019", 4, ("app/src/",))
    apply_overlay(SOURCE, "player-anr-phase2", 8, ("app/src/main/java/eu/kanade/tachiyomi/ui/player/", "app/src/test/java/eu/kanade/tachiyomi/ui/player/"))
    apply_overlay(SOURCE, "player-buffering-phase3", 5, ("app/src/main/java/eu/kanade/tachiyomi/ui/player/",))
    (SOURCE / "scripts").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "checks/installer_security_test.py", SOURCE / "scripts/installer_security_test.py")
    subprocess.run(["python3", "scripts/installer_security_test.py", "-v"], cwd=SOURCE, check=True)
    subprocess.run(["python3", str(ROOT / "checks/extension_phase2_test.py"), str(SOURCE)], check=True)
    subprocess.run(["python3", str(ROOT / "checks/branding_test.py"), str(SOURCE), "-v"], check=True)
    subprocess.run(["git", "add", "-A"], cwd=SOURCE, check=True)
    subprocess.run(["git", "-c", "user.name=Nimivue Public Build", "-c", "user.email=build@localhost", "commit", "-qm", "Verified 2019 base and Phase 3 buffering review source"], cwd=SOURCE, check=True)
    print("PASS: checksum-pinned 2012 application, reviewed 2013–2019 overlays and Phase 3 buffering review, static checks; no private history.")


if __name__ == "__main__":
    prepare()
